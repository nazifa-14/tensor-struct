from backend.catalog import MaterialCatalogEntry, load_material_catalog
from backend.schemas.common import CostRangeBDT, UncertaintyMetadata
from backend.schemas.intervention import (
    InterventionApplicabilitySchema,
    ScenarioEvaluationSchema,
)
from engines.interventions import (
    BuildingContextForIntervention,
    CostBandBDT,
    InterventionCandidate,
    ScenarioBundleSpec,
    run_intervention_scenario,
)
from engines.thermal_rc import RCHourlyInput, RCZoneParams


def catalog_entry_to_candidate(
    entry: MaterialCatalogEntry,
    *,
    region: str = "dhaka",
) -> InterventionCandidate:
    cost_schema = entry.regional_cost_per_m2.get(region, entry.base_cost_per_m2)
    cost_band = CostBandBDT(
        min_bdt=cost_schema.min_bdt,
        likely_bdt=cost_schema.likely_bdt,
        max_bdt=cost_schema.max_bdt,
        source=cost_schema.source,
        updated_date=cost_schema.updated_date.isoformat() if cost_schema.updated_date else None,
        region=cost_schema.region,
        price_basis=cost_schema.price_basis,
    )
    # Map high albedo or glazing/shading categories to solar gain reduction
    solar_red = 0.0
    if entry.category in {"reflective_coating", "solar_shading", "glazing_retrofit"}:
        solar_red = round(min(0.65, max(0.1, entry.albedo_frac * 0.5)), 3)

    return InterventionCandidate(
        id=entry.id,
        name=entry.name,
        category=entry.category,
        applicable_surfaces=tuple(entry.applicable_surfaces),
        applicable_archetypes=tuple(a.value for a in entry.applicable_archetypes),
        cost_per_m2=cost_band,
        target_u_value_w_m2k=entry.u_value_w_m2k,
        solar_gain_reduction_frac=solar_red,
        assumptions=tuple(entry.assumptions),
    )


def evaluate_catalog_scenario(
    *,
    scenario_id: str,
    scenario_name: str,
    material_ids: list[str],
    base_params: RCZoneParams,
    base_inputs: list[RCHourlyInput],
    ctx: BuildingContextForIntervention,
    delta_dry_bulb_k_delta: float = 0.0,
    region: str = "dhaka",
) -> ScenarioEvaluationSchema:
    catalog = load_material_catalog()
    candidates: list[InterventionCandidate] = []
    for mid in material_ids:
        entry = catalog.get_by_id(mid)
        if entry is None:
            raise ValueError(f"Unknown material catalog id: {mid}")
        candidates.append(catalog_entry_to_candidate(entry, region=region))

    outcome = run_intervention_scenario(
        base_params,
        base_inputs,
        ctx,
        ScenarioBundleSpec(
            scenario_id=scenario_id,
            scenario_name=scenario_name,
            delta_dry_bulb_k_delta=delta_dry_bulb_k_delta,
            interventions=tuple(candidates),
        ),
    )
    return ScenarioEvaluationSchema(
        scenario_id=outcome.scenario_id,
        scenario_name=outcome.scenario_name,
        delta_dry_bulb_k_delta=outcome.delta_dry_bulb_k_delta,
        applied_intervention_ids=list(outcome.applied_intervention_ids),
        total_cost=CostRangeBDT(
            min_bdt=outcome.total_cost.min_bdt,
            likely_bdt=outcome.total_cost.likely_bdt,
            max_bdt=outcome.total_cost.max_bdt,
            price_basis=outcome.total_cost.price_basis,
            region=region,
        ),
        baseline_peak_indoor_degc=outcome.baseline_peak_indoor_degc,
        scenario_peak_indoor_degc=outcome.scenario_peak_indoor_degc,
        peak_temp_change_k_delta=outcome.peak_temp_change_k_delta,
        baseline_cooling_kwh=outcome.baseline_cooling_kwh,
        scenario_cooling_kwh=outcome.scenario_cooling_kwh,
        cooling_reduction_pct=outcome.cooling_reduction_pct,
        baseline_exceedance_hours=outcome.baseline_exceedance_hours,
        scenario_exceedance_hours=outcome.scenario_exceedance_hours,
        overheat_hours_reduced=outcome.overheat_hours_reduced,
        assessments=[
            InterventionApplicabilitySchema(
                intervention_id=a.intervention_id,
                is_applicable=a.is_applicable,
                applicable_area_m2=a.applicable_area_m2,
                infeasible_reasons=list(a.infeasible_reasons),
                missing_data_flags=list(a.missing_data_flags),
                unsupported_assumptions=list(a.unsupported_assumptions),
            )
            for a in outcome.assessments
        ],
        uncertainty=UncertaintyMetadata(
            confidence_score=0.75,
            assumptions=list(outcome.assumptions),
            data_source="material_catalog_v1+thermal_rc",
        ),
        limitations=list(outcome.limitations),
    )
