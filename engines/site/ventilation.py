from dataclasses import dataclass
import math


@dataclass(frozen=True)
class VentilationThresholds:
    max_outdoor_temp_degc: float = 32.0
    min_cooling_delta_k_delta: float = 1.0
    max_relative_humidity_pct: float = 80.0
    max_aqi_us: float = 100.0
    max_noise_dba: float = 60.0
    min_wind_speed_m_s: float = 0.5


@dataclass(frozen=True)
class VentilationContextInput:
    outdoor_dry_bulb_degc: float | None
    indoor_dry_bulb_degc: float | None
    relative_humidity_pct: float | None
    aqi_us: float | None = None
    ambient_noise_dba: float | None = None
    wind_speed_m_s: float | None = None


@dataclass(frozen=True)
class VentilationAssessment:
    suitable_for_natural_ventilation: bool
    flags: tuple[str, ...]
    cooling_potential_k_delta: float | None
    missing_inputs: tuple[str, ...] = ()


def assess_ventilation_context(
    ctx: VentilationContextInput,
    thresholds: VentilationThresholds | None = None,
) -> VentilationAssessment:
    """Flag unsuitable microclimate/site conditions for natural ventilation."""
    th = thresholds or VentilationThresholds()
    flags: list[str] = []
    missing: list[str] = []

    if ctx.outdoor_dry_bulb_degc is None:
        missing.append("outdoor_dry_bulb_degc")
    if ctx.indoor_dry_bulb_degc is None:
        missing.append("indoor_dry_bulb_degc")
    if ctx.relative_humidity_pct is None:
        missing.append("relative_humidity_pct")

    if missing:
        flags.append("VENT_MISSING_DATA")

    cooling_delta: float | None = None
    if ctx.outdoor_dry_bulb_degc is not None and ctx.indoor_dry_bulb_degc is not None:
        cooling_delta = ctx.indoor_dry_bulb_degc - ctx.outdoor_dry_bulb_degc
        if cooling_delta < th.min_cooling_delta_k_delta:
            flags.append("VENT_NO_COOLING_POTENTIAL")

    if ctx.outdoor_dry_bulb_degc is not None and ctx.outdoor_dry_bulb_degc > th.max_outdoor_temp_degc:
        flags.append("VENT_HIGH_OUTDOOR_TEMP")

    if ctx.relative_humidity_pct is not None and ctx.relative_humidity_pct > th.max_relative_humidity_pct:
        flags.append("VENT_HIGH_HUMIDITY")

    if ctx.aqi_us is not None and ctx.aqi_us > th.max_aqi_us:
        flags.append("VENT_POOR_AQI")

    if ctx.ambient_noise_dba is not None and ctx.ambient_noise_dba > th.max_noise_dba:
        flags.append("VENT_HIGH_NOISE")

    if ctx.wind_speed_m_s is not None and ctx.wind_speed_m_s < th.min_wind_speed_m_s:
        flags.append("VENT_LOW_WIND")

    blocking_flags = {
        "VENT_MISSING_DATA",
        "VENT_NO_COOLING_POTENTIAL",
        "VENT_HIGH_OUTDOOR_TEMP",
        "VENT_HIGH_HUMIDITY",
        "VENT_POOR_AQI",
        "VENT_HIGH_NOISE",
    }
    suitable = not any(f in blocking_flags for f in flags)

    return VentilationAssessment(
        suitable_for_natural_ventilation=suitable,
        flags=tuple(flags),
        cooling_potential_k_delta=cooling_delta,
        missing_inputs=tuple(missing),
    )


def compute_wind_stack_ach(
    *,
    zone_volume_m3: float,
    opening_area_m2: float,
    wind_speed_m_s: float,
    indoor_degc: float,
    outdoor_degc: float,
    stack_height_m: float = 1.5,
    window_open_frac: float = 1.0,
    discharge_coeff: float = 0.65,
) -> float:
    """Estimate wind + stack natural ventilation ACH with occupant window-open fraction."""
    if zone_volume_m3 <= 0.0 or opening_area_m2 <= 0.0:
        return 0.0
    eff_area = opening_area_m2 * max(0.0, min(1.0, window_open_frac))
    if eff_area <= 0.0:
        return 0.0

    # Wind-driven flow (ASHRAE Handbook Fundamentals simplified): Q_w = C_v * A * U
    q_wind_m3_s = 0.35 * eff_area * max(0.0, wind_speed_m_s)
    # Stack-driven flow: Q_s = C_d * A * sqrt(2 * g * dH * |dT| / T_avg_K)
    t_avg_k = 273.15 + 0.5 * (indoor_degc + outdoor_degc)
    dt_k = abs(indoor_degc - outdoor_degc)
    q_stack_m3_s = discharge_coeff * eff_area * math.sqrt(
        max(0.0, 2.0 * 9.81 * max(0.1, stack_height_m) * dt_k / max(200.0, t_avg_k))
    )
    q_total_m3_s = math.hypot(q_wind_m3_s, q_stack_m3_s)
    return (q_total_m3_s * 3600.0) / zone_volume_m3
