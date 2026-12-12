from dataclasses import dataclass


@dataclass(frozen=True)
class SetpointComfortResult:
    setpoint_degc: float
    unmet_hours: int
    unmet_pct: float
    peak_deviation_k_delta: float


@dataclass(frozen=True)
class AdaptiveComfortResult:
    prevailing_mean_outdoor_degc: float
    neutral_temp_degc: float
    upper_80_degc: float
    lower_80_degc: float
    exceedance_hours: int
    exceedance_pct: float
    degree_hours_overheat_k_delta: float
    outside_applicability_range: bool = False
    applicability_flag: str | None = None
    fallback_setpoint_result: SetpointComfortResult | None = None


def compute_adaptive_comfort_ashrae55(
    outdoor_temps_degc: list[float],
    indoor_temps_degc: list[float],
    *,
    fallback_setpoint_degc: float = 28.0,
) -> AdaptiveComfortResult:
    """ASHRAE 55 adaptive comfort (80% acceptability) with setpoint fallback above 33.5 degC."""
    if not outdoor_temps_degc or len(outdoor_temps_degc) != len(indoor_temps_degc):
        raise ValueError("outdoor_temps_degc and indoor_temps_degc must be non-empty and equal length")

    t_pma = sum(outdoor_temps_degc) / len(outdoor_temps_degc)
    t_neutral = 17.8 + 0.31 * t_pma
    upper_80 = t_neutral + 3.5
    lower_80 = t_neutral - 3.5

    exceedance = [max(0.0, t_in - upper_80) for t_in in indoor_temps_degc]
    exceed_hours = sum(1 for d in exceedance if d > 0.0)
    outside_range = t_pma < 10.0 or t_pma > 33.5

    fallback_res: SetpointComfortResult | None = None
    flag: str | None = None
    if t_pma > 33.5:
        fallback_res = compute_setpoint_comfort(
            indoor_temps_degc, setpoint_degc=fallback_setpoint_degc
        )
        flag = "ASHRAE55_EXCEEDS_33_5_DEGC_SETPOINT_FALLBACK"
    elif t_pma < 10.0:
        flag = "ASHRAE55_OUTSIDE_10_33_5_DEGC_RANGE"

    return AdaptiveComfortResult(
        prevailing_mean_outdoor_degc=t_pma,
        neutral_temp_degc=t_neutral,
        upper_80_degc=upper_80,
        lower_80_degc=lower_80,
        exceedance_hours=exceed_hours,
        exceedance_pct=(exceed_hours / len(indoor_temps_degc)) * 100.0,
        degree_hours_overheat_k_delta=sum(exceedance),
        outside_applicability_range=outside_range,
        applicability_flag=flag,
        fallback_setpoint_result=fallback_res,
    )


def compute_setpoint_comfort(
    indoor_temps_degc: list[float],
    *,
    setpoint_degc: float,
    deadband_k_delta: float = 0.5,
) -> SetpointComfortResult:
    if not indoor_temps_degc:
        raise ValueError("indoor_temps_degc must not be empty")
    threshold = setpoint_degc + max(0.0, deadband_k_delta)
    deviations = [max(0.0, t - threshold) for t in indoor_temps_degc]
    unmet_hours = sum(1 for d in deviations if d > 0.0)
    return SetpointComfortResult(
        setpoint_degc=setpoint_degc,
        unmet_hours=unmet_hours,
        unmet_pct=(unmet_hours / len(indoor_temps_degc)) * 100.0,
        peak_deviation_k_delta=max(deviations),
    )
