from backend.services.intervention_service import evaluate_catalog_scenario
from engines.interventions import (
    BuildingContextForIntervention,
    CostBandBDT,
    InterventionCandidate,
    apply_intervention_deltas,
    check_intervention_applicability,
)
from engines.thermal_rc import RCHourlyInput, RCZoneParams, humidity_ratio_from_rh


def _base_params(is_conditioned: bool = False) -> RCZoneParams:
    return RCZoneParams(
        zone_id="dhaka-apt-top",
        floor_area_m2=100.0,
        volume_m3=300.0,
        opaque_ua_w_k=320.0,
        glazing_ua_w_k=60.0,
        solar_gain_factor_m2=8.0,
        thermal_capacitance_j_k=14_000_000.0,
        internal_gains_w=350.0,
        infiltration_ach=0.5,
        is_conditioned=is_conditioned,
        cooling_setpoint_degc=25.0 if is_conditioned else None,
        max_cooling_capacity_w=8000.0 if is_conditioned else 0.0,
    )


def _dhaka_day() -> list[RCHourlyInput]:
    w_out = humidity_ratio_from_rh(34.0, 62.0)
    return [
        RCHourlyInput(
            timestamp_iso=f"2025-05-15T{hr:02d}:00:00",
            outdoor_dry_bulb_degc=28.0 + (7.5 if 10 <= hr <= 17 else 0.0),
            outdoor_humidity_ratio_kg_kg=w_out,
            solar_irradiance_w_m2=850.0 if 9 <= hr <= 16 else 0.0,
            ventilation_ach=1.5 if hr < 7 or hr > 20 else 0.0,
        )
        for hr in range(24)
    ]


def test_applicability_constraints_and_missing_flags():
    ctx_missing_vent = BuildingContextForIntervention(
        archetype="office",
        roof_area_m2=100.0,
        wall_area_m2=120.0,
        window_area_m2=20.0,
        baseline_u_wall_w_m2k=2.2,
        baseline_u_roof_w_m2k=2.9,
        ventilation_suitable=None,
    )
    night_vent = InterventionCandidate(
        id="night-purge",
        name="Night Purge Ventilation",
        category="ventilation",
        applicable_surfaces=("window",),
        applicable_archetypes=("apartment", "classroom"),
        cost_per_m2=CostBandBDT(10.0, 20.0, 30.0),
        delta_ventilation_ach=2.0,
        requires_ventilation_suitability=True,
    )
    res = check_intervention_applicability(night_vent, ctx_missing_vent)
    assert res.is_applicable is False
    assert "ARCHETYPE_UNSUPPORTED:office" in res.infeasible_reasons
    assert "MISSING_VENTILATION_CONTEXT" in res.missing_data_flags


def test_apply_intervention_deltas_and_cost_bands():
    ctx = BuildingContextForIntervention(
        archetype="apartment",
        roof_area_m2=100.0,
        wall_area_m2=120.0,
        window_area_m2=20.0,
        baseline_u_wall_w_m2k=2.2,
        baseline_u_roof_w_m2k=2.9,
        ventilation_suitable=True,
    )
    cool_roof = InterventionCandidate(
        id="cool-roof",
        name="Cool Roof",
        category="reflective_coating",
        applicable_surfaces=("roof",),
        applicable_archetypes=("apartment",),
        cost_per_m2=CostBandBDT(285.0, 320.0, 365.0),
        target_u_value_w_m2k=2.1,
        solar_gain_reduction_frac=0.4,
    )
    mod = apply_intervention_deltas(_base_params(), [cool_roof], ctx)
    assert mod.applied_ids == ("cool-roof",)
    assert mod.params.opaque_ua_w_k < 320.0
    assert mod.params.solar_gain_factor_m2 < 8.0
    assert mod.total_cost.min_bdt == 28500.0
    assert mod.total_cost.likely_bdt == 32000.0
    assert mod.total_cost.max_bdt == 36500.0


def test_catalog_scenario_generation_and_tagging():
    ctx = BuildingContextForIntervention(
        archetype="apartment",
        roof_area_m2=100.0,
        wall_area_m2=120.0,
        window_area_m2=20.0,
        baseline_u_wall_w_m2k=2.2,
        baseline_u_roof_w_m2k=2.9,
        ventilation_suitable=False,
        ventilation_flags=("VENT_POOR_AQI",),
    )
    res = evaluate_catalog_scenario(
        scenario_id="scen-dhaka-heatwave",
        scenario_name="Dhaka +1.5K Cool Roof + XPS",
        material_ids=["cool-roof-elastomeric-coat", "xps-roof-insulation-50mm"],
        base_params=_base_params(is_conditioned=False),
        base_inputs=_dhaka_day(),
        ctx=ctx,
        delta_dry_bulb_k_delta=1.5,
        region="dhaka",
    )
    assert res.is_scenario is True
    assert res.scenario_tag == "scenario_not_forecast"
    assert res.baseline_cooling_kwh is None
    assert res.scenario_cooling_kwh is None
    assert res.cooling_reduction_pct is None
    assert res.total_cost.min_bdt <= res.total_cost.likely_bdt <= res.total_cost.max_bdt
    assert res.total_cost.likely_bdt > 0.0
    assert set(res.applied_intervention_ids) == {
        "cool-roof-elastomeric-coat",
        "xps-roof-insulation-50mm",
    }
