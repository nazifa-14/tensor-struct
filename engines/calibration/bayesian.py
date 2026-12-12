from dataclasses import dataclass
import math

from engines.thermal_rc import RCHourlyInput, RCZoneParams, simulate_rc_zone

from .sensors import SensorDataset


@dataclass(frozen=True)
class ParameterPosterior:
    name: str
    prior_mean: float
    prior_std: float
    posterior_mean: float
    posterior_p10: float
    posterior_p90: float
    units_note: str


@dataclass(frozen=True)
class CalibrationResult:
    sensor_id: str
    n_observations_used: int
    train_rmse_k_delta: float
    calibrated_params: RCZoneParams
    posteriors: tuple[ParameterPosterior, ...]
    data_sha256: str
    quality_flags: tuple[str, ...]
    assumptions: tuple[str, ...]
    limitations: tuple[str, ...]


def _weighted_quantile(values_weights: list[tuple[float, float]], q: float) -> float:
    sorted_vw = sorted(values_weights, key=lambda x: x[0])
    cum = 0.0
    for val, w in sorted_vw:
        cum += w
        if cum >= q - 1e-12:
            return val
    return sorted_vw[-1][0]


def _linspace(lo: float, hi: float, n: int) -> list[float]:
    if n <= 1:
        return [0.5 * (lo + hi)]
    step = (hi - lo) / (n - 1)
    return [lo + i * step for i in range(n)]


def calibrate_rc_bayesian(
    base_params: RCZoneParams,
    hourly_inputs: list[RCHourlyInput],
    sensor_dataset: SensorDataset,
    *,
    train_end_idx: int | None = None,
    n_grid: int = 5,
    obs_noise_k_delta: float = 0.5,
    initial_temp_degc: float = 26.0,
) -> CalibrationResult:
    """Deterministic grid-Bayesian calibration of UA scale, solar gain scale, and infiltration ACH."""
    end_idx = train_end_idx if train_end_idx is not None else len(hourly_inputs)
    train_inputs = hourly_inputs[:end_idx]
    if not train_inputs:
        raise ValueError("Training input slice must not be empty")

    obs_by_ts = {
        r.timestamp_iso: r.indoor_air_degc
        for r in sensor_dataset.records
        if r.indoor_air_degc is not None
    }
    aligned_indices = [i for i, inp in enumerate(train_inputs) if inp.timestamp_iso in obs_by_ts]
    if len(aligned_indices) < 3:
        raise ValueError("Need at least 3 non-missing aligned sensor observations for calibration")

    ua_grid = _linspace(0.6, 1.4, n_grid)
    sol_grid = _linspace(0.5, 1.5, n_grid)
    ach_grid = _linspace(0.2, 1.2, n_grid)

    priors = {
        "ua_scale_frac": (1.0, 0.25, "unitless multiplier on baseline UA"),
        "solar_gain_scale_frac": (1.0, 0.30, "unitless multiplier on solar_gain_factor_m2"),
        "infiltration_ach": (base_params.infiltration_ach, 0.35, "air changes per hour (_ach)"),
    }

    candidates: list[tuple[float, float, float, float]] = []
    max_log_p = -math.inf

    for ua_s in ua_grid:
        for sol_s in sol_grid:
            for ach in ach_grid:
                cand_params = RCZoneParams(
                    zone_id=base_params.zone_id,
                    floor_area_m2=base_params.floor_area_m2,
                    volume_m3=base_params.volume_m3,
                    opaque_ua_w_k=base_params.opaque_ua_w_k * ua_s,
                    glazing_ua_w_k=base_params.glazing_ua_w_k * ua_s,
                    solar_gain_factor_m2=base_params.solar_gain_factor_m2 * sol_s,
                    thermal_capacitance_j_k=base_params.thermal_capacitance_j_k,
                    internal_gains_w=base_params.internal_gains_w,
                    infiltration_ach=ach,
                    is_conditioned=base_params.is_conditioned,
                    cooling_setpoint_degc=base_params.cooling_setpoint_degc,
                    max_cooling_capacity_w=base_params.max_cooling_capacity_w,
                )
                sim = simulate_rc_zone(cand_params, train_inputs, initial_temp_degc=initial_temp_degc)
                sse = 0.0
                for idx in aligned_indices:
                    ts = train_inputs[idx].timestamp_iso
                    err = sim.hourly[idx].indoor_air_degc - obs_by_ts[ts]
                    sse += err * err

                log_lik = -0.5 * sse / (obs_noise_k_delta**2)
                log_prior = (
                    -0.5 * ((ua_s - priors["ua_scale_frac"][0]) / priors["ua_scale_frac"][1]) ** 2
                    - 0.5 * ((sol_s - priors["solar_gain_scale_frac"][0]) / priors["solar_gain_scale_frac"][1]) ** 2
                    - 0.5 * ((ach - priors["infiltration_ach"][0]) / priors["infiltration_ach"][1]) ** 2
                )
                log_p = log_lik + log_prior
                max_log_p = max(max_log_p, log_p)
                candidates.append((ua_s, sol_s, ach, log_p))

    raw_weights = [math.exp(lp - max_log_p) for _, _, _, lp in candidates]
    w_sum = sum(raw_weights)
    weights = [w / w_sum for w in raw_weights]

    ua_post_mean = sum(c[0] * w for c, w in zip(candidates, weights))
    sol_post_mean = sum(c[1] * w for c, w in zip(candidates, weights))
    ach_post_mean = sum(c[2] * w for c, w in zip(candidates, weights))

    calibrated_params = RCZoneParams(
        zone_id=base_params.zone_id,
        floor_area_m2=base_params.floor_area_m2,
        volume_m3=base_params.volume_m3,
        opaque_ua_w_k=base_params.opaque_ua_w_k * ua_post_mean,
        glazing_ua_w_k=base_params.glazing_ua_w_k * ua_post_mean,
        solar_gain_factor_m2=base_params.solar_gain_factor_m2 * sol_post_mean,
        thermal_capacitance_j_k=base_params.thermal_capacitance_j_k,
        internal_gains_w=base_params.internal_gains_w,
        infiltration_ach=ach_post_mean,
        is_conditioned=base_params.is_conditioned,
        cooling_setpoint_degc=base_params.cooling_setpoint_degc,
        max_cooling_capacity_w=base_params.max_cooling_capacity_w,
    )
    cal_sim = simulate_rc_zone(calibrated_params, train_inputs, initial_temp_degc=initial_temp_degc)
    train_sse = sum(
        (cal_sim.hourly[idx].indoor_air_degc - obs_by_ts[train_inputs[idx].timestamp_iso]) ** 2
        for idx in aligned_indices
    )
    train_rmse = math.sqrt(train_sse / len(aligned_indices))

    posteriors = (
        ParameterPosterior(
            name="ua_scale_frac",
            prior_mean=priors["ua_scale_frac"][0],
            prior_std=priors["ua_scale_frac"][1],
            posterior_mean=ua_post_mean,
            posterior_p10=_weighted_quantile([(c[0], w) for c, w in zip(candidates, weights)], 0.10),
            posterior_p90=_weighted_quantile([(c[0], w) for c, w in zip(candidates, weights)], 0.90),
            units_note=priors["ua_scale_frac"][2],
        ),
        ParameterPosterior(
            name="solar_gain_scale_frac",
            prior_mean=priors["solar_gain_scale_frac"][0],
            prior_std=priors["solar_gain_scale_frac"][1],
            posterior_mean=sol_post_mean,
            posterior_p10=_weighted_quantile([(c[1], w) for c, w in zip(candidates, weights)], 0.10),
            posterior_p90=_weighted_quantile([(c[1], w) for c, w in zip(candidates, weights)], 0.90),
            units_note=priors["solar_gain_scale_frac"][2],
        ),
        ParameterPosterior(
            name="infiltration_ach",
            prior_mean=priors["infiltration_ach"][0],
            prior_std=priors["infiltration_ach"][1],
            posterior_mean=ach_post_mean,
            posterior_p10=_weighted_quantile([(c[2], w) for c, w in zip(candidates, weights)], 0.10),
            posterior_p90=_weighted_quantile([(c[2], w) for c, w in zip(candidates, weights)], 0.90),
            units_note=priors["infiltration_ach"][2],
        ),
    )

    return CalibrationResult(
        sensor_id=sensor_dataset.sensor_id,
        n_observations_used=len(aligned_indices),
        train_rmse_k_delta=train_rmse,
        calibrated_params=calibrated_params,
        posteriors=posteriors,
        data_sha256=sensor_dataset.data_sha256,
        quality_flags=sensor_dataset.quality_flags,
        assumptions=(
            "Deterministic grid-Bayesian posterior with Gaussian priors and i.i.d. observation noise",
            f"Observation noise sigma assumed {obs_noise_k_delta} K",
        ),
        limitations=(
            "Missing sensor timestamps skipped (not interpolated)",
            "Thermal capacitance held fixed during 3-parameter calibration",
        ),
    )
