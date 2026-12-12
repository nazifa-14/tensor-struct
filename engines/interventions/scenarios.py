from dataclasses import dataclass

from engines.comfort import compute_adaptive_comfort_ashrae55
from engines.thermal_rc import RCHourlyInput, RCZoneParams, simulate_rc_zone

from .catalog_adapter import (
    ApplicabilityAssessment,
    BuildingContextForIntervention,
    CostBandBDT,
    InterventionCandidate,
    apply_intervention_deltas,
)


@dataclass(frozen=True)
class ScenarioBundleSpec:
    scenario_id: str
    scenario_name: str
    delta_dry_bulb_k_delta: float = 0.0
    interventions: tuple[InterventionCandidate, ...] = ()
    note: str = "Synthetic climate + intervention scenario; not a forecast."


@dataclass(frozen=True)
class ScenarioRunOutcome:
    scenario_id: str
    scenario_name: str
    scenario_tag: str
    is_scenario: bool
    delta_dry_bulb_k_delta: float
    applied_intervention_ids: tuple[str, ...]
    total_cost: CostBandBDT
    baseline_peak_indoor_degc: float
    scenario_peak_indoor_degc: float
    peak_temp_change_k_delta: float
    baseline_cooling_kwh: float | None
    scenario_cooling_kwh: float | None
    cooling_reduction_pct: float | None
    baseline_exceedance_hours: int | None
    scenario_exceedance_hours: int | None
    overheat_hours_reduced: int | None
    assessments: tuple[ApplicabilityAssessment, ...]
    assumptions: tuple[str, ...]
    limitations: tuple[str, ...]


def run_intervention_scenario(
    base_params: RCZoneParams,
    base_inputs: list[RCHourlyInput],
    ctx: BuildingContextForIntervention,
    spec: ScenarioBundleSpec,
    *,
    initial_temp_degc: float = 26.0,
) -> ScenarioRunOutcome:
    """Deterministically evaluate a morphed climate + intervention bundle scenario."""
    baseline_sim = simulate_rc_zone(base_params, base_inputs, initial_temp_degc=initial_temp_degc)

    scenario_inputs = [
        RCHourlyInput(
            timestamp_iso=inp.timestamp_iso,
            outdoor_dry_bulb_degc=inp.outdoor_dry_bulb_degc + spec.delta_dry_bulb_k_delta,
            outdoor_humidity_ratio_kg_kg=inp.outdoor_humidity_ratio_kg_kg,
            solar_irradiance_w_m2=inp.solar_irradiance_w_m2,
            ventilation_ach=inp.ventilation_ach,
            moisture_generation_kg_s=inp.moisture_generation_kg_s,
        )
        for inp in base_inputs
    ]

    mod = apply_intervention_deltas(base_params, list(spec.interventions), ctx)
    scen_sim = simulate_rc_zone(mod.params, scenario_inputs, initial_temp_degc=initial_temp_degc)

    cooling_reduction_pct: float | None = None
    base_exceed: int | None = None
    scen_exceed: int | None = None
    overheat_reduced: int | None = None

    if base_params.is_conditioned:
        if baseline_sim.total_cooling_kwh and baseline_sim.total_cooling_kwh > 0.0 and scen_sim.total_cooling_kwh is not None:
            cooling_reduction_pct = (
                (baseline_sim.total_cooling_kwh - scen_sim.total_cooling_kwh)
                / baseline_sim.total_cooling_kwh
            ) * 100.0
        else:
            cooling_reduction_pct = 0.0
    else:
        base_out = [i.outdoor_dry_bulb_degc for i in base_inputs]
        scen_out = [i.outdoor_dry_bulb_degc for i in scenario_inputs]
        base_in = [s.indoor_air_degc for s in baseline_sim.hourly]
        scen_in = [s.indoor_air_degc for s in scen_sim.hourly]
        base_comfort = compute_adaptive_comfort_ashrae55(base_out, base_in)
        scen_comfort = compute_adaptive_comfort_ashrae55(scen_out, scen_in)
        base_exceed = base_comfort.exceedance_hours
        scen_exceed = scen_comfort.exceedance_hours
        overheat_reduced = base_exceed - scen_exceed

    return ScenarioRunOutcome(
        scenario_id=spec.scenario_id,
        scenario_name=spec.scenario_name,
        scenario_tag="scenario_not_forecast",
        is_scenario=True,
        delta_dry_bulb_k_delta=spec.delta_dry_bulb_k_delta,
        applied_intervention_ids=mod.applied_ids,
        total_cost=mod.total_cost,
        baseline_peak_indoor_degc=baseline_sim.peak_indoor_degc,
        scenario_peak_indoor_degc=scen_sim.peak_indoor_degc,
        peak_temp_change_k_delta=scen_sim.peak_indoor_degc - baseline_sim.peak_indoor_degc,
        baseline_cooling_kwh=baseline_sim.total_cooling_kwh,
        scenario_cooling_kwh=scen_sim.total_cooling_kwh,
        cooling_reduction_pct=cooling_reduction_pct,
        baseline_exceedance_hours=base_exceed,
        scenario_exceedance_hours=scen_exceed,
        overheat_hours_reduced=overheat_reduced,
        assessments=mod.assessments,
        assumptions=baseline_sim.assumptions + mod.assumptions + (spec.note,),
        limitations=baseline_sim.limitations + mod.limitations,
    )
