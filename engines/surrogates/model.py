from dataclasses import dataclass
import math
import random
from typing import Literal

from engines.thermal_rc import (
    THERMAL_RC_ENGINE_VERSION,
    MultiNodeRCParams,
    RCHourlyInput,
    RCZoneParams,
    simulate_multinode_rc_zone,
    simulate_rc_zone,
)

FEATURE_NAMES = (
    "opaque_ua_w_k",
    "solar_gain_factor_m2",
    "infiltration_ach",
    "outdoor_temp_offset_k_delta",
)


@dataclass(frozen=True)
class TrainingDomainBounds:
    feature_names: tuple[str, ...]
    min_vals: tuple[float, ...]
    max_vals: tuple[float, ...]


@dataclass(frozen=True)
class SurrogateProvenance:
    model_id: str
    rc_model_type: Literal["1R1C", "2R2C"]
    engine_version: str
    n_training_samples: int
    train_rmse_k_delta: float
    residual_std_k_delta: float
    seed: int
    domain_bounds: TrainingDomainBounds
    assumptions: tuple[str, ...]
    limitations: tuple[str, ...]


def rc_params_to_multinode(p: RCZoneParams) -> MultiNodeRCParams:
    """Convert 1R1C zone params to 2R2C air/envelope-mass split (10%/90% capacitance)."""
    return MultiNodeRCParams(
        zone_id=p.zone_id,
        floor_area_m2=p.floor_area_m2,
        volume_m3=p.volume_m3,
        h_ext_to_mass_w_k=p.opaque_ua_w_k,
        h_mass_to_air_w_k=max(50.0, p.opaque_ua_w_k * 1.5),
        h_glazing_w_k=p.glazing_ua_w_k,
        solar_gain_to_air_m2=p.solar_gain_factor_m2 * 0.25,
        solar_gain_to_mass_m2=p.solar_gain_factor_m2 * 0.75,
        air_capacitance_j_k=max(100_000.0, p.thermal_capacitance_j_k * 0.1),
        mass_capacitance_j_k=max(500_000.0, p.thermal_capacitance_j_k * 0.9),
        internal_gains_w=p.internal_gains_w,
        infiltration_ach=p.infiltration_ach,
        is_conditioned=p.is_conditioned,
        cooling_setpoint_degc=p.cooling_setpoint_degc,
        max_cooling_capacity_w=p.max_cooling_capacity_w,
    )


@dataclass(frozen=True)
class SurrogatePrediction:
    predicted_peak_degc: float
    interval_p10_degc: float
    interval_p90_degc: float
    uncertainty_k_delta: float
    is_out_of_domain: bool
    domain_violations: tuple[str, ...]
    provenance: SurrogateProvenance


def _solve_linear_system(a: list[list[float]], b: list[float]) -> list[float]:
    """Pure-Python Gaussian elimination with partial pivoting."""
    n = len(b)
    aug = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(aug[r][col]))
        aug[col], aug[pivot] = aug[pivot], aug[col]
        if abs(aug[col][col]) < 1e-12:
            raise ValueError("Singular matrix in surrogate fit")
        inv = 1.0 / aug[col][col]
        for j in range(col, n + 1):
            aug[col][j] *= inv
        for r in range(n):
            if r != col and aug[r][col] != 0.0:
                factor = aug[r][col]
                for j in range(col, n + 1):
                    aug[r][j] -= factor * aug[col][j]
    return [aug[i][n] for i in range(n)]


class SurrogateModel:
    """Ridge-regularized linear surrogate with explicit training-domain bounds."""

    def __init__(
        self,
        weights: tuple[float, ...],
        means: tuple[float, ...],
        stds: tuple[float, ...],
        provenance: SurrogateProvenance,
    ) -> None:
        self.weights = weights
        self.means = means
        self.stds = stds
        self.provenance = provenance

    def _design_row(self, feats: tuple[float, ...]) -> list[float]:
        normed = [(f - m) / (s if s > 1e-9 else 1.0) for f, m, s in zip(feats, self.means, self.stds)]
        return [1.0, *normed]

    def predict(
        self,
        *,
        opaque_ua_w_k: float,
        solar_gain_factor_m2: float,
        infiltration_ach: float,
        outdoor_temp_offset_k_delta: float = 0.0,
    ) -> SurrogatePrediction:
        feats = (
            opaque_ua_w_k,
            solar_gain_factor_m2,
            infiltration_ach,
            outdoor_temp_offset_k_delta,
        )
        bounds = self.provenance.domain_bounds
        violations: list[str] = []
        for name, val, lo, hi in zip(bounds.feature_names, feats, bounds.min_vals, bounds.max_vals):
            if val < lo or val > hi:
                violations.append(f"{name}={val:.3f} outside [{lo:.3f}, {hi:.3f}]")

        row = self._design_row(feats)
        pred = sum(w * x for w, x in zip(self.weights, row))

        is_ood = len(violations) > 0
        base_unc = max(0.15, 1.28 * self.provenance.residual_std_k_delta)
        unc = base_unc * (2.5 if is_ood else 1.0)

        return SurrogatePrediction(
            predicted_peak_degc=pred,
            interval_p10_degc=pred - unc,
            interval_p90_degc=pred + unc,
            uncertainty_k_delta=unc,
            is_out_of_domain=is_ood,
            domain_violations=tuple(violations),
            provenance=self.provenance,
        )


def train_rc_surrogate(
    base_params: RCZoneParams,
    base_inputs: list[RCHourlyInput],
    *,
    n_samples: int = 24,
    seed: int = 42,
    model_id: str = "rc_surrogate_v1",
    rc_model_type: Literal["1R1C", "2R2C"] = "1R1C",
    ridge_lambda: float = 1e-3,
    initial_temp_degc: float = 26.0,
) -> SurrogateModel:
    """Train deterministic ridge surrogate from bounded 1R1C or 2R2C RC physics samples."""
    if n_samples < 8:
        raise ValueError("n_samples must be >= 8")

    rng = random.Random(seed)
    ua_lo, ua_hi = 0.6 * base_params.opaque_ua_w_k, 1.3 * base_params.opaque_ua_w_k
    sol_lo, sol_hi = 0.4 * base_params.solar_gain_factor_m2, 1.4 * base_params.solar_gain_factor_m2
    ach_lo, ach_hi = 0.2, 1.5
    off_lo, off_hi = 0.0, 3.5

    raw_x: list[tuple[float, float, float, float]] = []
    targets: list[float] = []

    for _ in range(n_samples):
        ua = rng.uniform(ua_lo, ua_hi)
        sol = rng.uniform(sol_lo, sol_hi)
        ach = rng.uniform(ach_lo, ach_hi)
        off = rng.uniform(off_lo, off_hi)

        p = RCZoneParams(
            zone_id=base_params.zone_id,
            floor_area_m2=base_params.floor_area_m2,
            volume_m3=base_params.volume_m3,
            opaque_ua_w_k=ua,
            glazing_ua_w_k=base_params.glazing_ua_w_k,
            solar_gain_factor_m2=sol,
            thermal_capacitance_j_k=base_params.thermal_capacitance_j_k,
            internal_gains_w=base_params.internal_gains_w,
            infiltration_ach=ach,
            is_conditioned=base_params.is_conditioned,
            cooling_setpoint_degc=base_params.cooling_setpoint_degc,
            max_cooling_capacity_w=base_params.max_cooling_capacity_w,
        )
        inps = [
            RCHourlyInput(
                timestamp_iso=i.timestamp_iso,
                outdoor_dry_bulb_degc=i.outdoor_dry_bulb_degc + off,
                outdoor_humidity_ratio_kg_kg=i.outdoor_humidity_ratio_kg_kg,
                solar_irradiance_w_m2=i.solar_irradiance_w_m2,
                ventilation_ach=i.ventilation_ach,
                moisture_generation_kg_s=i.moisture_generation_kg_s,
            )
            for i in base_inputs
        ]
        if rc_model_type == "2R2C":
            sim_peak = simulate_multinode_rc_zone(
                rc_params_to_multinode(p),
                inps,
                initial_air_degc=initial_temp_degc,
                initial_mass_degc=initial_temp_degc,
            ).peak_indoor_degc
        else:
            sim_peak = simulate_rc_zone(p, inps, initial_temp_degc=initial_temp_degc).peak_indoor_degc
        raw_x.append((ua, sol, ach, off))
        targets.append(sim_peak)

    n_feat = len(FEATURE_NAMES)
    means = tuple(sum(r[j] for r in raw_x) / n_samples for j in range(n_feat))
    stds = tuple(
        math.sqrt(sum((r[j] - means[j]) ** 2 for r in raw_x) / n_samples) for j in range(n_feat)
    )
    min_vals = tuple(min(r[j] for r in raw_x) for j in range(n_feat))
    max_vals = tuple(max(r[j] for r in raw_x) for j in range(n_feat))

    design = [
        [1.0] + [(r[j] - means[j]) / (stds[j] if stds[j] > 1e-9 else 1.0) for j in range(n_feat)]
        for r in raw_x
    ]
    dim = n_feat + 1
    xtx = [[0.0] * dim for _ in range(dim)]
    xty = [0.0] * dim
    for row, y in zip(design, targets):
        for i in range(dim):
            xty[i] += row[i] * y
            for j in range(dim):
                xtx[i][j] += row[i] * row[j]
    for i in range(1, dim):
        xtx[i][i] += ridge_lambda

    weights = tuple(_solve_linear_system(xtx, xty))
    preds = [sum(w * x for w, x in zip(weights, row)) for row in design]
    sq_errs = [(p - y) ** 2 for p, y in zip(preds, targets)]
    rmse = math.sqrt(sum(sq_errs) / n_samples)
    resid_std = math.sqrt(sum(sq_errs) / max(1, n_samples - dim))

    provenance = SurrogateProvenance(
        model_id=model_id,
        rc_model_type=rc_model_type,
        engine_version=THERMAL_RC_ENGINE_VERSION,
        n_training_samples=n_samples,
        train_rmse_k_delta=rmse,
        residual_std_k_delta=resid_std,
        seed=seed,
        domain_bounds=TrainingDomainBounds(
            feature_names=FEATURE_NAMES,
            min_vals=min_vals,
            max_vals=max_vals,
        ),
        assumptions=(
            "Ridge-regularized linear surrogate trained on 1R1C physics samples",
            "Used only for pre-filtering; top candidates and OOD inputs require RC physics re-check",
        ),
        limitations=(
            "Linear feature basis may underfit strong nonlinear saturation",
            "Valid only within TrainingDomainBounds",
        ),
    )
    return SurrogateModel(weights=weights, means=means, stds=stds, provenance=provenance)
