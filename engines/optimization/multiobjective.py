from dataclasses import dataclass
import math
import random
from typing import Literal

from engines.comfort import compute_adaptive_comfort_ashrae55
from engines.interventions import (
    BuildingContextForIntervention,
    CostBandBDT,
    InterventionCandidate,
)
from engines.thermal_rc import RCHourlyInput, RCZoneParams

from .constraints import OptimizationConstraints
from .enumerate import CandidatePortfolio, evaluate_portfolio

RobustMode = Literal["worst_case", "regret_spread", "percentile"]


def _dominates(a: CandidatePortfolio, b: CandidatePortfolio) -> bool:
    objs_a = (a.objective_cost_likely_bdt, a.objective_peak_degc, a.objective_exceedance_hours)
    objs_b = (b.objective_cost_likely_bdt, b.objective_peak_degc, b.objective_exceedance_hours)
    return all(x <= y for x, y in zip(objs_a, objs_b)) and any(x < y for x, y in zip(objs_a, objs_b))


def extract_pareto_frontier(
    portfolios: list[CandidatePortfolio] | tuple[CandidatePortfolio, ...],
) -> tuple[CandidatePortfolio, ...]:
    feasible = [p for p in portfolios if p.constraints.is_feasible]
    frontier: list[CandidatePortfolio] = []
    for cand in feasible:
        if not any(_dominates(other, cand) for other in feasible if other is not cand):
            frontier.append(cand)
    frontier.sort(key=lambda p: (p.objective_cost_likely_bdt, p.objective_peak_degc))
    return tuple(frontier)


def _fast_non_dominated_sort(pop: list[CandidatePortfolio]) -> list[list[int]]:
    fronts: list[list[int]] = [[]]
    dom_counts = [0] * len(pop)
    dominates_list: list[list[int]] = [[] for _ in pop]

    for i in range(len(pop)):
        for j in range(i + 1, len(pop)):
            # Feasible strictly dominates infeasible
            i_feas = pop[i].constraints.is_feasible
            j_feas = pop[j].constraints.is_feasible
            if i_feas and not j_feas:
                dominates_list[i].append(j)
                dom_counts[j] += 1
            elif j_feas and not i_feas:
                dominates_list[j].append(i)
                dom_counts[i] += 1
            elif _dominates(pop[i], pop[j]):
                dominates_list[i].append(j)
                dom_counts[j] += 1
            elif _dominates(pop[j], pop[i]):
                dominates_list[j].append(i)
                dom_counts[i] += 1
        if dom_counts[i] == 0:
            fronts[0].append(i)

    idx = 0
    while fronts[idx]:
        next_front: list[int] = []
        for i in fronts[idx]:
            for j in dominates_list[i]:
                dom_counts[j] -= 1
                if dom_counts[j] == 0:
                    next_front.append(j)
        idx += 1
        fronts.append(next_front)
    return fronts[:-1]


def nsga2_optimize(
    base_params: RCZoneParams,
    base_inputs: list[RCHourlyInput],
    ctx: BuildingContextForIntervention,
    candidates: list[InterventionCandidate],
    constraints: OptimizationConstraints,
    *,
    delta_dry_bulb_k_delta: float = 0.0,
    population_size: int = 24,
    generations: int = 10,
    seed: int = 42,
    initial_temp_degc: float = 26.0,
) -> tuple[CandidatePortfolio, ...]:
    """Deterministic NSGA-II style multi-objective search with RC physics evaluation."""
    n = len(candidates)
    if n == 0:
        return ()

    rng = random.Random(seed)
    cache: dict[tuple[int, ...], CandidatePortfolio] = {}

    def _eval(mask: tuple[int, ...]) -> CandidatePortfolio:
        if mask not in cache:
            bundle = tuple(candidates[i] for i, bit in enumerate(mask) if bit)
            cache[mask] = evaluate_portfolio(
                base_params,
                base_inputs,
                ctx,
                bundle,
                constraints,
                delta_dry_bulb_k_delta=delta_dry_bulb_k_delta,
                initial_temp_degc=initial_temp_degc,
            )
        return cache[mask]

    # Seed with empty + singletons + random masks
    masks: list[tuple[int, ...]] = [tuple(0 for _ in range(n))]
    for i in range(n):
        masks.append(tuple(1 if j == i else 0 for j in range(n)))
    while len(masks) < population_size:
        masks.append(tuple(rng.randint(0, 1) for _ in range(n)))

    for _ in range(generations):
        offspring: list[tuple[int, ...]] = []
        while len(offspring) < population_size:
            p1, p2 = rng.sample(masks, 2)
            cut = rng.randint(1, n) if n > 1 else 1
            child = list(p1[:cut] + p2[cut:])
            for k in range(n):
                if rng.random() < (1.0 / max(1, n)):
                    child[k] = 1 - child[k]
            offspring.append(tuple(child))

        combined_masks = list(dict.fromkeys(masks + offspring))
        pop = [_eval(m) for m in combined_masks]
        fronts = _fast_non_dominated_sort(pop)

        next_masks: list[tuple[int, ...]] = []
        for front in fronts:
            if len(next_masks) + len(front) <= population_size:
                next_masks.extend(combined_masks[idx] for idx in front)
            else:
                remaining = population_size - len(next_masks)
                front_sorted = sorted(
                    front,
                    key=lambda idx: (pop[idx].objective_cost_likely_bdt, pop[idx].objective_peak_degc),
                )
                next_masks.extend(combined_masks[idx] for idx in front_sorted[:remaining])
                break
        masks = next_masks

    all_evaluated = list(cache.values())
    return extract_pareto_frontier(all_evaluated)


@dataclass(frozen=True)
class RobustPortfolioEvaluation:
    bundle_ids: tuple[str, ...]
    scenario_deltas_k_delta: tuple[float, ...]
    worst_case_peak_degc: float
    p90_peak_degc: float
    worst_case_exceedance_hours: int
    peak_spread_k_delta: float
    max_regret_k_delta: float
    total_cost: CostBandBDT
    is_feasible_all_scenarios: bool
    hard_violations: tuple[str, ...] = ()
    soft_warnings: tuple[str, ...] = ()
    scenario_tag: str = "scenario_not_forecast"
    is_scenario: bool = True


def _p90(values: list[float]) -> float:
    s = sorted(values)
    if len(s) == 1:
        return s[0]
    pos = 0.90 * (len(s) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    return s[lo] if lo == hi else s[lo] * (1.0 - (pos - lo)) + s[hi] * (pos - lo)


def evaluate_robust_portfolios(
    base_params: RCZoneParams,
    base_inputs: list[RCHourlyInput],
    ctx: BuildingContextForIntervention,
    bundles: list[tuple[InterventionCandidate, ...]],
    scenario_deltas_k_delta: list[float],
    constraints: OptimizationConstraints,
    *,
    mode: RobustMode = "worst_case",
    window_open_fracs: list[float] | None = None,
    initial_temp_degc: float = 26.0,
) -> list[RobustPortfolioEvaluation]:
    """Evaluate bundles across scenarios + occupant window_open_frac without fabricating probabilities."""
    if not bundles or not scenario_deltas_k_delta:
        raise ValueError("bundles and scenario_deltas_k_delta must be non-empty")

    win_fracs = window_open_fracs or [1.0]
    ensemble_cases: list[tuple[float, float]] = [
        (delta, max(0.0, min(1.0, wf))) for delta in scenario_deltas_k_delta for wf in win_fracs
    ]

    # Detect mixed adaptive vs. setpoint-fallback comfort across scenario deltas
    has_adaptive = False
    has_fallback = False
    for delta in scenario_deltas_k_delta:
        out_t = [i.outdoor_dry_bulb_degc + delta for i in base_inputs]
        c_res = compute_adaptive_comfort_ashrae55(out_t, out_t)
        if c_res.applicability_flag == "ASHRAE55_EXCEEDS_33_5_DEGC_SETPOINT_FALLBACK":
            has_fallback = True
        else:
            has_adaptive = True
    mixed_comfort = has_adaptive and has_fallback

    # Matrix [bundle_idx][case_idx]
    matrix: list[list[CandidatePortfolio]] = []
    for bundle in bundles:
        row: list[CandidatePortfolio] = []
        for delta, wf in ensemble_cases:
            scaled_inputs = [
                RCHourlyInput(
                    timestamp_iso=i.timestamp_iso,
                    outdoor_dry_bulb_degc=i.outdoor_dry_bulb_degc,
                    outdoor_humidity_ratio_kg_kg=i.outdoor_humidity_ratio_kg_kg,
                    solar_irradiance_w_m2=i.solar_irradiance_w_m2,
                    ventilation_ach=i.ventilation_ach * wf,
                    moisture_generation_kg_s=i.moisture_generation_kg_s,
                )
                for i in base_inputs
            ]
            row.append(
                evaluate_portfolio(
                    base_params,
                    scaled_inputs,
                    ctx,
                    bundle,
                    constraints,
                    delta_dry_bulb_k_delta=delta,
                    scenario_prefix=f"robust_{delta:+.1f}k_w{wf:.2f}",
                    initial_temp_degc=initial_temp_degc,
                )
            )
        matrix.append(row)

    best_peak_per_scen = [
        min(matrix[b_idx][s_idx].objective_peak_degc for b_idx in range(len(bundles)))
        for s_idx in range(len(ensemble_cases))
    ]

    results: list[RobustPortfolioEvaluation] = []
    for b_idx, row in enumerate(matrix):
        peaks = [p.objective_peak_degc for p in row]
        exceeds = [p.objective_exceedance_hours for p in row]
        regrets = [peaks[s_idx] - best_peak_per_scen[s_idx] for s_idx in range(len(row))]
        hard = tuple(dict.fromkeys(v for p in row for v in p.constraints.hard_violations))
        soft_list = [w for p in row for w in p.constraints.soft_warnings]
        if mixed_comfort:
            soft_list.append("MIXED_ADAPTIVE_AND_SETPOINT_FALLBACK_COMFORT")
        soft = tuple(dict.fromkeys(soft_list))
        results.append(
            RobustPortfolioEvaluation(
                bundle_ids=row[0].bundle_ids,
                scenario_deltas_k_delta=tuple(scenario_deltas_k_delta),
                worst_case_peak_degc=max(peaks),
                p90_peak_degc=_p90(peaks),
                worst_case_exceedance_hours=max(exceeds),
                peak_spread_k_delta=max(peaks) - min(peaks),
                max_regret_k_delta=max(regrets),
                total_cost=row[0].outcome.total_cost,
                is_feasible_all_scenarios=all(p.constraints.is_feasible for p in row),
                hard_violations=hard,
                soft_warnings=soft,
            )
        )

    if mode == "regret_spread":
        results.sort(key=lambda r: (not r.is_feasible_all_scenarios, r.max_regret_k_delta, r.peak_spread_k_delta))
    elif mode == "percentile":
        results.sort(key=lambda r: (not r.is_feasible_all_scenarios, r.p90_peak_degc, r.total_cost.likely_bdt))
    else:
        results.sort(key=lambda r: (not r.is_feasible_all_scenarios, r.worst_case_peak_degc, r.total_cost.likely_bdt))
    return results
