from backend.catalog import load_material_catalog
from backend.schemas.common import CostRangeBDT, UncertaintyMetadata
from backend.schemas.optimization import (
    MultiObjectiveOptimizationResultSchema,
    PortfolioOptionSchema,
    RobustPortfolioSchema,
)
from backend.services.intervention_service import catalog_entry_to_candidate
from engines.interventions import BuildingContextForIntervention
from engines.optimization import (
    OptimizationConstraints,
    RobustMode,
    enumerate_portfolios,
    evaluate_robust_portfolios,
    extract_pareto_frontier,
    nsga2_optimize,
)
from engines.thermal_rc import RCHourlyInput, RCZoneParams


def optimize_catalog_bundles(
    *,
    material_ids: list[str],
    base_params: RCZoneParams,
    base_inputs: list[RCHourlyInput],
    ctx: BuildingContextForIntervention,
    constraints: OptimizationConstraints,
    delta_dry_bulb_k_delta: float = 0.0,
    region: str = "dhaka",
    use_exact: bool = True,
) -> MultiObjectiveOptimizationResultSchema:
    catalog = load_material_catalog()
    candidates = []
    for mid in material_ids:
        entry = catalog.get_by_id(mid)
        if entry is None:
            raise ValueError(f"Unknown material catalog id: {mid}")
        candidates.append(catalog_entry_to_candidate(entry, region=region))

    infeasible_count = 0
    if use_exact:
        enum_res = enumerate_portfolios(
            base_params,
            base_inputs,
            ctx,
            candidates,
            constraints,
            delta_dry_bulb_k_delta=delta_dry_bulb_k_delta,
        )
        pareto = extract_pareto_frontier(enum_res.feasible)
        infeasible_count = len(enum_res.infeasible)
    else:
        pareto = nsga2_optimize(
            base_params,
            base_inputs,
            ctx,
            candidates,
            constraints,
            delta_dry_bulb_k_delta=delta_dry_bulb_k_delta,
        )

    options = [
        PortfolioOptionSchema(
            bundle_ids=list(p.bundle_ids),
            cost_range_bdt=CostRangeBDT(
                min_bdt=p.outcome.total_cost.min_bdt,
                likely_bdt=p.outcome.total_cost.likely_bdt,
                max_bdt=p.outcome.total_cost.max_bdt,
                region=region,
                price_basis=p.outcome.total_cost.price_basis,
            ),
            peak_indoor_degc=p.objective_peak_degc,
            exceedance_hours=p.objective_exceedance_hours,
            cooling_kwh=p.objective_cooling_kwh,
            is_feasible=p.constraints.is_feasible,
            hard_violations=list(p.constraints.hard_violations),
            soft_warnings=list(p.constraints.soft_warnings),
        )
        for p in pareto
    ]
    return MultiObjectiveOptimizationResultSchema(
        budget_bdt=constraints.budget_bdt,
        pareto_frontier=options,
        infeasible_count=infeasible_count,
        uncertainty=UncertaintyMetadata(
            confidence_score=0.78,
            assumptions=[
                f"Budget basis: {constraints.budget_basis}",
                "Every candidate evaluated via RC thermal physics",
            ],
            data_source="optimization_rc",
        ),
    )


def evaluate_robust_catalog_bundles(
    *,
    material_id_bundles: list[list[str]],
    base_params: RCZoneParams,
    base_inputs: list[RCHourlyInput],
    ctx: BuildingContextForIntervention,
    scenario_deltas_k_delta: list[float],
    constraints: OptimizationConstraints,
    mode: RobustMode = "worst_case",
    region: str = "dhaka",
) -> list[RobustPortfolioSchema]:
    catalog = load_material_catalog()
    bundles = []
    for id_list in material_id_bundles:
        cands = []
        for mid in id_list:
            entry = catalog.get_by_id(mid)
            if entry is None:
                raise ValueError(f"Unknown material catalog id: {mid}")
            cands.append(catalog_entry_to_candidate(entry, region=region))
        bundles.append(tuple(cands))

    evals = evaluate_robust_portfolios(
        base_params,
        base_inputs,
        ctx,
        bundles,
        scenario_deltas_k_delta,
        constraints,
        mode=mode,
    )
    return [
        RobustPortfolioSchema(
            bundle_ids=list(ev.bundle_ids),
            scenario_deltas_k_delta=list(ev.scenario_deltas_k_delta),
            worst_case_peak_degc=ev.worst_case_peak_degc,
            p90_peak_degc=ev.p90_peak_degc,
            worst_case_exceedance_hours=ev.worst_case_exceedance_hours,
            peak_spread_k_delta=ev.peak_spread_k_delta,
            max_regret_k_delta=ev.max_regret_k_delta,
            cost_range_bdt=CostRangeBDT(
                min_bdt=ev.total_cost.min_bdt,
                likely_bdt=ev.total_cost.likely_bdt,
                max_bdt=ev.total_cost.max_bdt,
                region=region,
                price_basis=ev.total_cost.price_basis,
            ),
            is_feasible_all_scenarios=ev.is_feasible_all_scenarios,
            hard_violations=list(ev.hard_violations),
            soft_warnings=list(ev.soft_warnings),
        )
        for ev in evals
    ]
