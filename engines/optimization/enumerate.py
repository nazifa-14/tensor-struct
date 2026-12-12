from dataclasses import dataclass
from itertools import combinations

from engines.interventions import (
    BuildingContextForIntervention,
    InterventionCandidate,
    ScenarioBundleSpec,
    ScenarioRunOutcome,
    run_intervention_scenario,
)
from engines.thermal_rc import RCHourlyInput, RCZoneParams

from .constraints import (
    ConstraintEvaluation,
    OptimizationConstraints,
    evaluate_bundle_constraints,
)


@dataclass(frozen=True)
class CandidatePortfolio:
    bundle_ids: tuple[str, ...]
    outcome: ScenarioRunOutcome
    constraints: ConstraintEvaluation
    objective_cost_likely_bdt: float
    objective_peak_degc: float
    objective_exceedance_hours: int
    objective_cooling_kwh: float | None


@dataclass(frozen=True)
class EnumerationResult:
    feasible: tuple[CandidatePortfolio, ...]
    infeasible: tuple[CandidatePortfolio, ...]
    total_evaluated: int
    best_feasible: CandidatePortfolio | None


def evaluate_portfolio(
    base_params: RCZoneParams,
    base_inputs: list[RCHourlyInput],
    ctx: BuildingContextForIntervention,
    bundle: tuple[InterventionCandidate, ...],
    constraints: OptimizationConstraints,
    *,
    delta_dry_bulb_k_delta: float = 0.0,
    scenario_prefix: str = "opt",
    initial_temp_degc: float = 26.0,
) -> CandidatePortfolio:
    ids = tuple(c.id for c in bundle)
    spec = ScenarioBundleSpec(
        scenario_id=f"{scenario_prefix}:{'+'.join(ids) or 'baseline'}",
        scenario_name="Optimization candidate scenario",
        delta_dry_bulb_k_delta=delta_dry_bulb_k_delta,
        interventions=bundle,
    )
    outcome = run_intervention_scenario(
        base_params, base_inputs, ctx, spec, initial_temp_degc=initial_temp_degc
    )
    ceval = evaluate_bundle_constraints(outcome, constraints, bundle_size=len(bundle))
    return CandidatePortfolio(
        bundle_ids=ids,
        outcome=outcome,
        constraints=ceval,
        objective_cost_likely_bdt=outcome.total_cost.likely_bdt,
        objective_peak_degc=outcome.scenario_peak_indoor_degc,
        objective_exceedance_hours=outcome.scenario_exceedance_hours or 0,
        objective_cooling_kwh=outcome.scenario_cooling_kwh,
    )


def enumerate_portfolios(
    base_params: RCZoneParams,
    base_inputs: list[RCHourlyInput],
    ctx: BuildingContextForIntervention,
    candidates: list[InterventionCandidate],
    constraints: OptimizationConstraints,
    *,
    delta_dry_bulb_k_delta: float = 0.0,
    max_exact_candidates: int = 10,
    initial_temp_degc: float = 26.0,
) -> EnumerationResult:
    if len(candidates) > max_exact_candidates:
        raise ValueError(
            f"Candidate count {len(candidates)} exceeds max_exact_candidates={max_exact_candidates}"
        )

    max_k = constraints.max_bundle_size if constraints.max_bundle_size is not None else len(candidates)
    feasible: list[CandidatePortfolio] = []
    infeasible: list[CandidatePortfolio] = []

    for r in range(0, min(len(candidates), max_k) + 1):
        for combo in combinations(candidates, r):
            port = evaluate_portfolio(
                base_params,
                base_inputs,
                ctx,
                combo,
                constraints,
                delta_dry_bulb_k_delta=delta_dry_bulb_k_delta,
                initial_temp_degc=initial_temp_degc,
            )
            if port.constraints.is_feasible:
                feasible.append(port)
            else:
                infeasible.append(port)

    feasible.sort(
        key=lambda p: (
            p.objective_peak_degc,
            p.objective_exceedance_hours,
            p.objective_cost_likely_bdt,
        )
    )
    return EnumerationResult(
        feasible=tuple(feasible),
        infeasible=tuple(infeasible),
        total_evaluated=len(feasible) + len(infeasible),
        best_feasible=feasible[0] if feasible else None,
    )
