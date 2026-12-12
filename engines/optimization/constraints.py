from dataclasses import dataclass
from typing import Literal

from engines.interventions import ScenarioRunOutcome

BudgetBasis = Literal["likely_bdt", "max_bdt"]


@dataclass(frozen=True)
class OptimizationConstraints:
    budget_bdt: float
    budget_basis: BudgetBasis = "likely_bdt"
    max_peak_indoor_degc: float | None = None
    max_exceedance_hours: int | None = None
    min_cooling_reduction_pct: float | None = None
    max_bundle_size: int | None = None


@dataclass(frozen=True)
class ConstraintEvaluation:
    is_feasible: bool
    hard_violations: tuple[str, ...] = ()
    soft_warnings: tuple[str, ...] = ()


def evaluate_bundle_constraints(
    outcome: ScenarioRunOutcome,
    constraints: OptimizationConstraints,
    *,
    bundle_size: int | None = None,
) -> ConstraintEvaluation:
    hard: list[str] = []
    soft: list[str] = []

    if constraints.max_bundle_size is not None and bundle_size is not None:
        if bundle_size > constraints.max_bundle_size:
            hard.append(f"BUNDLE_SIZE_EXCEEDED:{bundle_size}>{constraints.max_bundle_size}")

    for assess in outcome.assessments:
        if not assess.is_applicable:
            hard.append(f"INAPPLICABLE_INTERVENTION:{assess.intervention_id}")

    if constraints.budget_basis == "max_bdt":
        if outcome.total_cost.max_bdt > constraints.budget_bdt:
            hard.append("BUDGET_EXCEEDED_MAX")
    else:
        if outcome.total_cost.likely_bdt > constraints.budget_bdt:
            hard.append("BUDGET_EXCEEDED_LIKELY")
        elif outcome.total_cost.max_bdt > constraints.budget_bdt:
            soft.append("MAX_COST_EXCEEDS_BUDGET")

    if (
        constraints.max_peak_indoor_degc is not None
        and outcome.scenario_peak_indoor_degc > constraints.max_peak_indoor_degc
    ):
        hard.append("PEAK_TEMP_EXCEEDED")

    if constraints.max_exceedance_hours is not None:
        if outcome.scenario_exceedance_hours is None:
            hard.append("EXCEEDANCE_HOURS_UNAVAILABLE")
        elif outcome.scenario_exceedance_hours > constraints.max_exceedance_hours:
            hard.append("EXCEEDANCE_HOURS_EXCEEDED")

    if constraints.min_cooling_reduction_pct is not None:
        if outcome.cooling_reduction_pct is None:
            hard.append("COOLING_REDUCTION_UNAVAILABLE_FREE_RUNNING")
        elif outcome.cooling_reduction_pct < constraints.min_cooling_reduction_pct:
            hard.append("COOLING_REDUCTION_BELOW_MIN")

    return ConstraintEvaluation(
        is_feasible=len(hard) == 0,
        hard_violations=tuple(hard),
        soft_warnings=tuple(soft),
    )
