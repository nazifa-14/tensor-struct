from dataclasses import dataclass
import math
import random

from engines.thermal_rc import RCHourlyInput, RCZoneParams, simulate_rc_zone


@dataclass(frozen=True)
class SensitivityParameterRank:
    parameter_name: str
    mu_abs_k_delta: float
    sigma_k_delta: float
    rank: int
    bounds_note: str


@dataclass(frozen=True)
class MorrisSensitivityResult:
    design_id: str
    n_trajectories: int
    seed: int
    target_metric: str
    rankings: tuple[SensitivityParameterRank, ...]
    scenario_tag: str
    is_scenario: bool
    assumptions: tuple[str, ...]
    limitations: tuple[str, ...]


_PARAM_BOUNDS: tuple[tuple[str, float, float, str], ...] = (
    ("opaque_ua_scale_frac", 0.7, 1.3, "0.7-1.3x baseline UA"),
    ("solar_gain_scale_frac", 0.6, 1.4, "0.6-1.4x baseline solar gain factor"),
    ("infiltration_ach", 0.2, 1.2, "0.2-1.2 ACH"),
    ("thermal_capacitance_scale_frac", 0.7, 1.3, "0.7-1.3x baseline capacitance"),
    ("outdoor_temp_offset_k_delta", 0.0, 3.0, "0.0-3.0 K scenario offset"),
)


def _eval_peak_degc(
    base_params: RCZoneParams,
    base_inputs: list[RCHourlyInput],
    unit_vec: list[float],
    initial_temp_degc: float,
) -> float:
    vals = [lo + u * (hi - lo) for (_, lo, hi, _), u in zip(_PARAM_BOUNDS, unit_vec)]
    ua_scale, sol_scale, inf_ach, cap_scale, temp_offset = vals

    params = RCZoneParams(
        zone_id=base_params.zone_id,
        floor_area_m2=base_params.floor_area_m2,
        volume_m3=base_params.volume_m3,
        opaque_ua_w_k=base_params.opaque_ua_w_k * ua_scale,
        glazing_ua_w_k=base_params.glazing_ua_w_k * ua_scale,
        solar_gain_factor_m2=base_params.solar_gain_factor_m2 * sol_scale,
        thermal_capacitance_j_k=base_params.thermal_capacitance_j_k * cap_scale,
        internal_gains_w=base_params.internal_gains_w,
        infiltration_ach=inf_ach,
        is_conditioned=base_params.is_conditioned,
        cooling_setpoint_degc=base_params.cooling_setpoint_degc,
        max_cooling_capacity_w=base_params.max_cooling_capacity_w,
    )
    inputs = [
        RCHourlyInput(
            timestamp_iso=i.timestamp_iso,
            outdoor_dry_bulb_degc=i.outdoor_dry_bulb_degc + temp_offset,
            outdoor_humidity_ratio_kg_kg=i.outdoor_humidity_ratio_kg_kg,
            solar_irradiance_w_m2=i.solar_irradiance_w_m2,
            ventilation_ach=i.ventilation_ach,
            moisture_generation_kg_s=i.moisture_generation_kg_s,
        )
        for i in base_inputs
    ]
    return simulate_rc_zone(params, inputs, initial_temp_degc=initial_temp_degc).peak_indoor_degc


def run_morris_sensitivity(
    base_params: RCZoneParams,
    base_inputs: list[RCHourlyInput],
    *,
    design_id: str = "design-1",
    n_trajectories: int = 6,
    seed: int = 42,
    initial_temp_degc: float = 26.0,
) -> MorrisSensitivityResult:
    """Morris elementary-effects sensitivity screening on peak_indoor_degc."""
    if n_trajectories < 2:
        raise ValueError("n_trajectories must be >= 2")

    rng = random.Random(seed)
    k = len(_PARAM_BOUNDS)
    # 4-level grid {0, 1/3, 2/3, 1} with step delta = 2/3
    levels = (0.0, 1.0 / 3.0, 2.0 / 3.0, 1.0)
    delta = 2.0 / 3.0

    ee_by_param: list[list[float]] = [[] for _ in range(k)]

    for _ in range(n_trajectories):
        x = [rng.choice(levels[:2]) for _ in range(k)]
        y_curr = _eval_peak_degc(base_params, base_inputs, x, initial_temp_degc)
        order = list(range(k))
        rng.shuffle(order)

        for idx in order:
            x_next = list(x)
            step = delta if x_next[idx] + delta <= 1.0 + 1e-9 else -delta
            x_next[idx] = max(0.0, min(1.0, x_next[idx] + step))
            y_next = _eval_peak_degc(base_params, base_inputs, x_next, initial_temp_degc)
            ee = (y_next - y_curr) / abs(step)
            ee_by_param[idx].append(ee)
            x = x_next
            y_curr = y_next

    stats: list[tuple[str, float, float, str]] = []
    for idx, (name, _, _, note) in enumerate(_PARAM_BOUNDS):
        ees = ee_by_param[idx]
        mu_abs = sum(abs(e) for e in ees) / len(ees)
        mean_ee = sum(ees) / len(ees)
        var_ee = sum((e - mean_ee) ** 2 for e in ees) / max(1, len(ees) - 1)
        stats.append((name, mu_abs, math.sqrt(var_ee), note))

    stats.sort(key=lambda s: (-s[1], s[0]))
    rankings = tuple(
        SensitivityParameterRank(
            parameter_name=name,
            mu_abs_k_delta=mu_abs,
            sigma_k_delta=sigma,
            rank=rank_idx,
            bounds_note=note,
        )
        for rank_idx, (name, mu_abs, sigma, note) in enumerate(stats, start=1)
    )

    return MorrisSensitivityResult(
        design_id=design_id,
        n_trajectories=n_trajectories,
        seed=seed,
        target_metric="peak_indoor_degc",
        rankings=rankings,
        scenario_tag="scenario_not_forecast",
        is_scenario=True,
        assumptions=(
            "4-level Morris elementary effects grid (delta=2/3 over normalized [0,1] parameter bounds)",
            "Uniform parameter ranges assumed for screening; not empirical priors",
        ),
        limitations=(
            "Screening method ranks relative sensitivity; does not quantify higher-order Sobol indices",
        ),
    )
