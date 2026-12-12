from dataclasses import dataclass
import math

RHO_AIR_KG_M3 = 1.2
CP_AIR_J_KGK = 1005.0
THERMAL_RC_ENGINE_VERSION = "0.2.0"


@dataclass(frozen=True)
class RCZoneParams:
    zone_id: str
    floor_area_m2: float
    volume_m3: float
    opaque_ua_w_k: float
    glazing_ua_w_k: float
    solar_gain_factor_m2: float
    thermal_capacitance_j_k: float
    internal_gains_w: float = 0.0
    infiltration_ach: float = 0.5
    is_conditioned: bool = False
    cooling_setpoint_degc: float | None = None
    max_cooling_capacity_w: float = 0.0


@dataclass(frozen=True)
class RCHourlyInput:
    timestamp_iso: str
    outdoor_dry_bulb_degc: float
    outdoor_humidity_ratio_kg_kg: float
    solar_irradiance_w_m2: float
    ventilation_ach: float = 0.0
    moisture_generation_kg_s: float = 0.0


@dataclass(frozen=True)
class RCHourlyState:
    timestamp_iso: str
    indoor_air_degc: float
    thermal_mass_degc: float
    indoor_humidity_ratio_kg_kg: float
    sensible_cooling_w: float
    sensible_cooling_kwh: float
    total_ach: float


@dataclass(frozen=True)
class RCSimulationResult:
    zone_id: str
    is_conditioned: bool
    hourly: tuple[RCHourlyState, ...]
    peak_indoor_degc: float
    mean_indoor_degc: float
    total_cooling_kwh: float | None
    assumptions: tuple[str, ...]
    limitations: tuple[str, ...]


def humidity_ratio_from_rh(
    temp_degc: float,
    rh_pct: float,
    pressure_pa: float = 101325.0,
) -> float:
    """Compute humidity ratio (kg_water / kg_dry_air) via Magnus saturation pressure."""
    clamped_rh = max(0.0, min(100.0, rh_pct)) / 100.0
    p_sat_pa = 610.94 * math.exp((17.625 * temp_degc) / (temp_degc + 243.04))
    p_v = clamped_rh * p_sat_pa
    denom = max(1.0, pressure_pa - p_v)
    return 0.62198 * (p_v / denom)


def simulate_rc_zone(
    params: RCZoneParams,
    inputs: list[RCHourlyInput],
    *,
    initial_temp_degc: float = 26.0,
    initial_humidity_ratio_kg_kg: float = 0.012,
    dt_s: float = 3600.0,
) -> RCSimulationResult:
    """Deterministic implicit 1R1C thermal + moisture balance solver."""
    if not inputs:
        raise ValueError("inputs must not be empty")
    if params.thermal_capacitance_j_k <= 0.0 or params.volume_m3 <= 0.0:
        raise ValueError("thermal_capacitance_j_k and volume_m3 must be positive")

    t_mass = initial_temp_degc
    w_in = initial_humidity_ratio_kg_kg
    h_env = params.opaque_ua_w_k + params.glazing_ua_w_k
    air_mass_kg = RHO_AIR_KG_M3 * params.volume_m3

    states: list[RCHourlyState] = []
    total_cooling_kwh = 0.0

    for step in inputs:
        total_ach = max(0.0, params.infiltration_ach + step.ventilation_ach)
        m_dot_air_kg_s = air_mass_kg * (total_ach / 3600.0)
        h_vent = m_dot_air_kg_s * CP_AIR_J_KGK
        h_total = h_env + h_vent
        q_solar = max(0.0, step.solar_irradiance_w_m2) * params.solar_gain_factor_m2
        q_gains = q_solar + params.internal_gains_w

        # Implicit Euler step: C * (T_next - T_prev)/dt = H_total * (T_out - T_next) + Q_gains
        c_over_dt = params.thermal_capacitance_j_k / dt_s
        t_free = (c_over_dt * t_mass + h_total * step.outdoor_dry_bulb_degc + q_gains) / (
            c_over_dt + h_total
        )

        q_cool_w = 0.0
        t_next = t_free
        if (
            params.is_conditioned
            and params.cooling_setpoint_degc is not None
            and params.max_cooling_capacity_w > 0.0
            and t_free > params.cooling_setpoint_degc
        ):
            q_req_w = (c_over_dt + h_total) * (t_free - params.cooling_setpoint_degc)
            q_cool_w = min(params.max_cooling_capacity_w, max(0.0, q_req_w))
            t_next = (
                c_over_dt * t_mass
                + h_total * step.outdoor_dry_bulb_degc
                + q_gains
                - q_cool_w
            ) / (c_over_dt + h_total)

        q_cool_kwh = (q_cool_w * (dt_s / 3600.0)) / 1000.0
        total_cooling_kwh += q_cool_kwh

        # Implicit moisture balance: M_air * (W_next - W_prev)/dt = m_dot * (W_out - W_next) + m_gen
        m_over_dt = air_mass_kg / dt_s
        w_next = (
            m_over_dt * w_in
            + m_dot_air_kg_s * step.outdoor_humidity_ratio_kg_kg
            + step.moisture_generation_kg_s
        ) / (m_over_dt + m_dot_air_kg_s)

        t_mass = t_next
        w_in = max(0.0, w_next)
        states.append(
            RCHourlyState(
                timestamp_iso=step.timestamp_iso,
                indoor_air_degc=t_next,
                thermal_mass_degc=t_mass,
                indoor_humidity_ratio_kg_kg=w_in,
                sensible_cooling_w=q_cool_w if params.is_conditioned else 0.0,
                sensible_cooling_kwh=q_cool_kwh if params.is_conditioned else 0.0,
                total_ach=total_ach,
            )
        )

    temps = [s.indoor_air_degc for s in states]
    return RCSimulationResult(
        zone_id=params.zone_id,
        is_conditioned=params.is_conditioned,
        hourly=tuple(states),
        peak_indoor_degc=max(temps),
        mean_indoor_degc=sum(temps) / len(temps),
        total_cooling_kwh=total_cooling_kwh if params.is_conditioned else None,
        assumptions=(
            "Single-zone lumped 1R1C implicit Euler thermal network",
            "Well-mixed indoor air and moisture node",
        ),
        limitations=(
            "1R1C validity limit: lumps air and heavy RCC mass into one node (use 2R2C simulate_multinode_rc_zone for high-mass phase lag)",
            "Latent load / dehumidification not modeled for conditioned spaces; sensible cooling only",
            "Inter-zone conductive coupling not active in single-zone call",
        ),
    )
