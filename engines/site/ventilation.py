from dataclasses import dataclass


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
