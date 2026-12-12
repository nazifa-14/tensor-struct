from backend.schemas.common import CostRangeBDT, UncertaintyMetadata
from backend.schemas.uncertainty import (
    MonteCarloResultSchema,
    MorrisSensitivityResultSchema,
    QuantileSummarySchema,
    SensitivityRankSchema,
)
from engines.interventions import CostBandBDT
from engines.sensitivity import run_morris_sensitivity
from engines.thermal_rc import RCHourlyInput, RCZoneParams
from engines.uncertainty import QuantileSummary, UncertaintyConfig, run_monte_carlo_uncertainty


def _to_quantile_schema(q: QuantileSummary) -> QuantileSummarySchema:
    return QuantileSummarySchema(
        p10=q.p10,
        p50=q.p50,
        p90=q.p90,
        min_val=q.min_val,
        max_val=q.max_val,
        spread_p90_p10=q.spread_p90_p10,
    )


def evaluate_design_uncertainty(
    *,
    design_id: str,
    base_params: RCZoneParams,
    base_inputs: list[RCHourlyInput],
    cost_range: CostRangeBDT,
    n_samples: int = 40,
    seed: int = 42,
    delta_dry_bulb_k_delta: float = 0.0,
    config: UncertaintyConfig | None = None,
) -> MonteCarloResultSchema:
    mc = run_monte_carlo_uncertainty(
        base_params,
        base_inputs,
        CostBandBDT(
            min_bdt=cost_range.min_bdt,
            likely_bdt=cost_range.likely_bdt,
            max_bdt=cost_range.max_bdt,
        ),
        design_id=design_id,
        n_samples=n_samples,
        seed=seed,
        config=config,
        delta_dry_bulb_k_delta=delta_dry_bulb_k_delta,
    )
    return MonteCarloResultSchema(
        design_id=mc.design_id,
        n_samples=mc.n_samples,
        seed=mc.seed,
        peak_indoor_degc=_to_quantile_schema(mc.peak_indoor_degc),
        exceedance_hours=_to_quantile_schema(mc.exceedance_hours) if mc.exceedance_hours else None,
        cooling_kwh=_to_quantile_schema(mc.cooling_kwh) if mc.cooling_kwh else None,
        cost_bdt=_to_quantile_schema(mc.cost_bdt),
        distribution_assumptions=list(mc.distribution_assumptions),
        limitations=list(mc.limitations),
        uncertainty=UncertaintyMetadata(
            confidence_score=0.75,
            assumptions=list(mc.distribution_assumptions),
            data_source="monte_carlo_rc",
        ),
    )


def evaluate_design_sensitivity(
    *,
    design_id: str,
    base_params: RCZoneParams,
    base_inputs: list[RCHourlyInput],
    n_trajectories: int = 6,
    seed: int = 42,
) -> MorrisSensitivityResultSchema:
    res = run_morris_sensitivity(
        base_params,
        base_inputs,
        design_id=design_id,
        n_trajectories=n_trajectories,
        seed=seed,
    )
    return MorrisSensitivityResultSchema(
        design_id=res.design_id,
        n_trajectories=res.n_trajectories,
        seed=res.seed,
        target_metric=res.target_metric,
        rankings=[
            SensitivityRankSchema(
                parameter_name=r.parameter_name,
                mu_abs_k_delta=r.mu_abs_k_delta,
                sigma_k_delta=r.sigma_k_delta,
                rank=r.rank,
                bounds_note=r.bounds_note,
            )
            for r in res.rankings
        ],
        uncertainty=UncertaintyMetadata(
            confidence_score=0.8,
            assumptions=list(res.assumptions),
            data_source="morris_screening_rc",
        ),
        limitations=list(res.limitations),
    )
