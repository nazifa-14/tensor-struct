from dataclasses import dataclass
import math

from engines.thermal_rc import (
    THERMAL_RC_ENGINE_VERSION,
    RCHourlyInput,
    RCZoneParams,
    compute_cvrmse_and_nmbe,
    simulate_rc_zone,
)

from .bayesian import CalibrationResult, _sim_hourly_temps
from .sensors import SensorDataset


@dataclass(frozen=True)
class HeldOutEvaluationResult:
    n_held_out_obs: int
    rmse_degc: float
    mae_degc: float
    bias_k_delta: float
    cvrmse_pct: float
    nmbe_pct: float
    coverage_80_frac: float
    coverage_80_pct: float
    baseline_rmse_degc: float
    skill_improvement_pct: float
    quality_flags: tuple[str, ...]
    limitations: tuple[str, ...]


def evaluate_held_out_calibration(
    base_params: RCZoneParams,
    calibration: CalibrationResult,
    hourly_inputs: list[RCHourlyInput],
    sensor_dataset: SensorDataset,
    *,
    train_end_idx: int,
    expected_engine_version: str = THERMAL_RC_ENGINE_VERSION,
    strict_version: bool = True,
    initial_temp_degc: float = 26.0,
) -> HeldOutEvaluationResult:
    """Evaluate calibrated parameters strictly on held-out out-of-sample sensor observations."""
    flags = list(sensor_dataset.quality_flags)
    if calibration.engine_version != expected_engine_version:
        if strict_version:
            raise ValueError(
                f"Stale calibration engine_version '{calibration.engine_version}' != '{expected_engine_version}'"
            )
        flags.append("STALE_ENGINE_VERSION")
    if not (0 < train_end_idx < len(hourly_inputs)):
        raise ValueError("train_end_idx must split hourly_inputs into non-empty train and held-out slices")

    obs_by_ts = {
        r.timestamp_iso: r.indoor_air_degc
        for r in sensor_dataset.records
        if r.indoor_air_degc is not None
    }
    held_indices = [
        i for i in range(train_end_idx, len(hourly_inputs)) if hourly_inputs[i].timestamp_iso in obs_by_ts
    ]
    if not held_indices:
        raise ValueError("No non-missing aligned sensor observations in held-out slice")

    base_temps = _sim_hourly_temps(base_params, hourly_inputs, calibration.rc_model_type, initial_temp_degc)
    cal_temps = _sim_hourly_temps(
        calibration.calibrated_params, hourly_inputs, calibration.rc_model_type, initial_temp_degc
    )

    # Construct 80% predictive interval from posterior UA/solar p10-p90 bounds + train residual
    p10_map = {p.name: p.posterior_p10 for p in calibration.posteriors}
    p90_map = {p.name: p.posterior_p90 for p in calibration.posteriors}

    lo_params = RCZoneParams(
        zone_id=base_params.zone_id,
        floor_area_m2=base_params.floor_area_m2,
        volume_m3=base_params.volume_m3,
        opaque_ua_w_k=base_params.opaque_ua_w_k * p90_map["ua_scale_frac"],
        glazing_ua_w_k=base_params.glazing_ua_w_k * p90_map["ua_scale_frac"],
        solar_gain_factor_m2=base_params.solar_gain_factor_m2 * p10_map["solar_gain_scale_frac"],
        thermal_capacitance_j_k=base_params.thermal_capacitance_j_k,
        internal_gains_w=base_params.internal_gains_w,
        infiltration_ach=p90_map["infiltration_ach"],
        is_conditioned=base_params.is_conditioned,
        cooling_setpoint_degc=base_params.cooling_setpoint_degc,
        max_cooling_capacity_w=base_params.max_cooling_capacity_w,
    )
    hi_params = RCZoneParams(
        zone_id=base_params.zone_id,
        floor_area_m2=base_params.floor_area_m2,
        volume_m3=base_params.volume_m3,
        opaque_ua_w_k=base_params.opaque_ua_w_k * p10_map["ua_scale_frac"],
        glazing_ua_w_k=base_params.glazing_ua_w_k * p10_map["ua_scale_frac"],
        solar_gain_factor_m2=base_params.solar_gain_factor_m2 * p90_map["solar_gain_scale_frac"],
        thermal_capacitance_j_k=base_params.thermal_capacitance_j_k,
        internal_gains_w=base_params.internal_gains_w,
        infiltration_ach=p10_map["infiltration_ach"],
        is_conditioned=base_params.is_conditioned,
        cooling_setpoint_degc=base_params.cooling_setpoint_degc,
        max_cooling_capacity_w=base_params.max_cooling_capacity_w,
    )
    lo_sim = simulate_rc_zone(lo_params, hourly_inputs, initial_temp_degc=initial_temp_degc)
    hi_sim = simulate_rc_zone(hi_params, hourly_inputs, initial_temp_degc=initial_temp_degc)

    errs: list[float] = []
    preds: list[float] = []
    obs_vals: list[float] = []
    base_sq_errs: list[float] = []
    covered = 0
    resid_margin = max(0.25, 1.28 * calibration.train_rmse_k_delta)

    for idx in held_indices:
        ts = hourly_inputs[idx].timestamp_iso
        obs = obs_by_ts[ts]
        pred = cal_temps[idx]
        base_pred = base_temps[idx]
        preds.append(pred)
        obs_vals.append(obs)
        errs.append(pred - obs)
        base_sq_errs.append((base_pred - obs) ** 2)

        t_lo = min(lo_sim.hourly[idx].indoor_air_degc, hi_sim.hourly[idx].indoor_air_degc) - resid_margin
        t_hi = max(lo_sim.hourly[idx].indoor_air_degc, hi_sim.hourly[idx].indoor_air_degc) + resid_margin
        if t_lo <= obs <= t_hi:
            covered += 1

    n = len(errs)
    rmse = math.sqrt(sum(e * e for e in errs) / n)
    mae = sum(abs(e) for e in errs) / n
    bias = sum(errs) / n
    cvrmse_pct, nmbe_pct = compute_cvrmse_and_nmbe(preds, obs_vals)
    base_rmse = math.sqrt(sum(base_sq_errs) / n)
    cov_frac = covered / n
    skill_pct = ((base_rmse - rmse) / base_rmse * 100.0) if base_rmse > 1e-9 else 0.0

    return HeldOutEvaluationResult(
        n_held_out_obs=n,
        rmse_degc=rmse,
        mae_degc=mae,
        bias_k_delta=bias,
        cvrmse_pct=cvrmse_pct,
        nmbe_pct=nmbe_pct,
        coverage_80_frac=cov_frac,
        coverage_80_pct=cov_frac * 100.0,
        baseline_rmse_degc=base_rmse,
        skill_improvement_pct=skill_pct,
        quality_flags=tuple(dict.fromkeys(flags)),
        limitations=(
            "Predictive interval combines parameter p10/p90 envelope with +/-1.28*train_rmse residual margin",
        ),
    )
