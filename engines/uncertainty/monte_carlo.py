from dataclasses import dataclass
import math
import random
from typing import Literal

from engines.comfort import compute_adaptive_comfort_ashrae55
from engines.interventions import CostBandBDT
from engines.thermal_rc import RCHourlyInput, RCZoneParams, simulate_rc_zone

DistributionKind = Literal["triangular", "uniform"]


@dataclass(frozen=True)
class UncertaintyConfig:
    ua_scale_bounds: tuple[float, float, float] = (0.85, 1.0, 1.15)
    solar_gain_scale_bounds: tuple[float, float, float] = (0.85, 1.0, 1.15)
    infiltration_ach_bounds: tuple[float, float, float] = (0.3, 0.5, 0.8)
    window_open_frac_bounds: tuple[float, float, float] = (0.2, 0.6, 1.0)
    distribution: DistributionKind = "triangular"


@dataclass(frozen=True)
class QuantileSummary:
    p10: float
    p50: float
    p90: float
    min_val: float
    max_val: float
    spread_p90_p10: float


@dataclass(frozen=True)
class MonteCarloResult:
    design_id: str
    n_samples: int
    seed: int
    peak_indoor_degc: QuantileSummary
    exceedance_hours: QuantileSummary | None
    cooling_kwh: QuantileSummary | None
    cost_bdt: QuantileSummary
    scenario_tag: str
    is_scenario: bool
    distribution_assumptions: tuple[str, ...]
    limitations: tuple[str, ...]


def _quantile(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        raise ValueError("Cannot compute quantile of empty list")
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = q * (len(sorted_vals) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def _summarize(values: list[float]) -> QuantileSummary:
    s = sorted(values)
    p10 = _quantile(s, 0.10)
    p50 = _quantile(s, 0.50)
    p90 = _quantile(s, 0.90)
    return QuantileSummary(
        p10=p10,
        p50=p50,
        p90=p90,
        min_val=s[0],
        max_val=s[-1],
        spread_p90_p10=p90 - p10,
    )


def _sample_triplet(rng: random.Random, bounds: tuple[float, float, float], kind: DistributionKind) -> float:
    lo, mode, hi = bounds
    if math.isclose(lo, hi, abs_tol=1e-12):
        return lo
    if kind == "uniform":
        return rng.uniform(lo, hi)
    return rng.triangular(lo, hi, mode)


def run_monte_carlo_uncertainty(
    base_params: RCZoneParams,
    base_inputs: list[RCHourlyInput],
    cost_band: CostBandBDT,
    *,
    design_id: str = "design-1",
    n_samples: int = 40,
    seed: int = 42,
    config: UncertaintyConfig | None = None,
    delta_dry_bulb_k_delta: float = 0.0,
    initial_temp_degc: float = 26.0,
) -> MonteCarloResult:
    """Deterministic-seeded Monte Carlo uncertainty evaluation over explicit parameter bounds."""
    if n_samples < 2:
        raise ValueError("n_samples must be >= 2")
    cfg = config or UncertaintyConfig()
    rng = random.Random(seed)

    scen_inputs = [
        RCHourlyInput(
            timestamp_iso=inp.timestamp_iso,
            outdoor_dry_bulb_degc=inp.outdoor_dry_bulb_degc + delta_dry_bulb_k_delta,
            outdoor_humidity_ratio_kg_kg=inp.outdoor_humidity_ratio_kg_kg,
            solar_irradiance_w_m2=inp.solar_irradiance_w_m2,
            ventilation_ach=inp.ventilation_ach,
            moisture_generation_kg_s=inp.moisture_generation_kg_s,
        )
        for inp in base_inputs
    ]
    out_temps = [i.outdoor_dry_bulb_degc for i in scen_inputs]

    peaks: list[float] = []
    exceeds: list[float] = []
    coolings: list[float] = []
    costs: list[float] = []

    for _ in range(n_samples):
        ua_scale = _sample_triplet(rng, cfg.ua_scale_bounds, cfg.distribution)
        sol_scale = _sample_triplet(rng, cfg.solar_gain_scale_bounds, cfg.distribution)
        inf_ach = _sample_triplet(rng, cfg.infiltration_ach_bounds, cfg.distribution)
        win_open_frac = max(0.0, min(1.0, _sample_triplet(rng, cfg.window_open_frac_bounds, cfg.distribution)))
        cost_sample = _sample_triplet(
            rng, (cost_band.min_bdt, cost_band.likely_bdt, cost_band.max_bdt), cfg.distribution
        )

        sampled_inputs = [
            RCHourlyInput(
                timestamp_iso=inp.timestamp_iso,
                outdoor_dry_bulb_degc=inp.outdoor_dry_bulb_degc,
                outdoor_humidity_ratio_kg_kg=inp.outdoor_humidity_ratio_kg_kg,
                solar_irradiance_w_m2=inp.solar_irradiance_w_m2,
                ventilation_ach=inp.ventilation_ach * win_open_frac,
                moisture_generation_kg_s=inp.moisture_generation_kg_s,
            )
            for inp in scen_inputs
        ]

        sampled_params = RCZoneParams(
            zone_id=base_params.zone_id,
            floor_area_m2=base_params.floor_area_m2,
            volume_m3=base_params.volume_m3,
            opaque_ua_w_k=base_params.opaque_ua_w_k * ua_scale,
            glazing_ua_w_k=base_params.glazing_ua_w_k * ua_scale,
            solar_gain_factor_m2=base_params.solar_gain_factor_m2 * sol_scale,
            thermal_capacitance_j_k=base_params.thermal_capacitance_j_k,
            internal_gains_w=base_params.internal_gains_w,
            infiltration_ach=inf_ach,
            is_conditioned=base_params.is_conditioned,
            cooling_setpoint_degc=base_params.cooling_setpoint_degc,
            max_cooling_capacity_w=base_params.max_cooling_capacity_w,
        )
        sim = simulate_rc_zone(sampled_params, sampled_inputs, initial_temp_degc=initial_temp_degc)
        peaks.append(sim.peak_indoor_degc)
        costs.append(cost_sample)

        if base_params.is_conditioned:
            if sim.total_cooling_kwh is not None:
                coolings.append(sim.total_cooling_kwh)
        else:
            comfort = compute_adaptive_comfort_ashrae55(
                out_temps, [s.indoor_air_degc for s in sim.hourly]
            )
            exceeds.append(float(comfort.exceedance_hours))

    assumptions = [
        f"Assumed {cfg.distribution} distributions over explicit min/likely/max bounds (no empirical distribution fabricated)",
        f"UA scale bounds: {cfg.ua_scale_bounds}",
        f"Solar gain scale bounds: {cfg.solar_gain_scale_bounds}",
        f"Infiltration ACH bounds: {cfg.infiltration_ach_bounds}",
        f"Occupant window_open_frac bounds: {cfg.window_open_frac_bounds}",
    ]
    limitations = [
        "Parameters sampled independently without cross-correlation",
        "Weather series held deterministic for scenario delta; only envelope/infiltration/cost varied",
    ]
    if math.isclose(cost_band.min_bdt, cost_band.max_bdt, abs_tol=1e-9):
        limitations.append("Cost band has zero spread (min_bdt == max_bdt); cost uncertainty collapsed to point")

    return MonteCarloResult(
        design_id=design_id,
        n_samples=n_samples,
        seed=seed,
        peak_indoor_degc=_summarize(peaks),
        exceedance_hours=_summarize(exceeds) if not base_params.is_conditioned else None,
        cooling_kwh=_summarize(coolings) if base_params.is_conditioned else None,
        cost_bdt=_summarize(costs),
        scenario_tag="scenario_not_forecast",
        is_scenario=True,
        distribution_assumptions=tuple(assumptions),
        limitations=tuple(limitations),
    )
