from backend.schemas.calibration import (
    CalibrationReportSchema,
    HeldOutEvaluationSchema,
    ParameterPosteriorSchema,
)
from backend.schemas.common import UncertaintyMetadata
from engines.calibration import (
    calibrate_rc_bayesian,
    evaluate_held_out_calibration,
    parse_sensor_csv,
)
from engines.thermal_rc import RCHourlyInput, RCZoneParams


def calibrate_and_evaluate_from_csv(
    *,
    csv_text: str,
    sensor_id: str,
    base_params: RCZoneParams,
    hourly_inputs: list[RCHourlyInput],
    train_end_idx: int,
    source: str = "csv_upload",
    n_grid: int = 5,
    initial_temp_degc: float = 26.0,
) -> CalibrationReportSchema:
    dataset = parse_sensor_csv(csv_text, sensor_id=sensor_id, source=source)
    cal = calibrate_rc_bayesian(
        base_params,
        hourly_inputs,
        dataset,
        train_end_idx=train_end_idx,
        n_grid=n_grid,
        initial_temp_degc=initial_temp_degc,
    )
    held = evaluate_held_out_calibration(
        base_params,
        cal,
        hourly_inputs,
        dataset,
        train_end_idx=train_end_idx,
        initial_temp_degc=initial_temp_degc,
    )
    return CalibrationReportSchema(
        sensor_id=cal.sensor_id,
        n_observations_used=cal.n_observations_used,
        train_rmse_k_delta=cal.train_rmse_k_delta,
        data_sha256=cal.data_sha256,
        missingness_frac=dataset.missingness_frac,
        gap_count=dataset.gap_count,
        quality_flags=list(cal.quality_flags),
        posteriors=[
            ParameterPosteriorSchema(
                name=p.name,
                prior_mean=p.prior_mean,
                prior_std=p.prior_std,
                posterior_mean=p.posterior_mean,
                posterior_p10=p.posterior_p10,
                posterior_p90=p.posterior_p90,
                units_note=p.units_note,
            )
            for p in cal.posteriors
        ],
        held_out=HeldOutEvaluationSchema(
            n_held_out_obs=held.n_held_out_obs,
            rmse_degc=held.rmse_degc,
            mae_degc=held.mae_degc,
            bias_k_delta=held.bias_k_delta,
            cvrmse_pct=held.cvrmse_pct,
            nmbe_pct=held.nmbe_pct,
            coverage_80_frac=held.coverage_80_frac,
            coverage_80_pct=held.coverage_80_pct,
            baseline_rmse_degc=held.baseline_rmse_degc,
            skill_improvement_pct=held.skill_improvement_pct,
            quality_flags=list(held.quality_flags),
            limitations=list(held.limitations),
        ),
        uncertainty=UncertaintyMetadata(
            confidence_score=0.8 if dataset.missingness_frac < 0.2 else 0.6,
            assumptions=list(cal.assumptions),
            data_source=source,
        ),
        limitations=list(cal.limitations),
    )
