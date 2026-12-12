from dataclasses import dataclass

from .network import CP_AIR_J_KGK, RHO_AIR_KG_M3, RCHourlyInput


@dataclass(frozen=True)
class MultiNodeRCParams:
    """2R2C thermal network separating indoor air/light mass from heavy envelope thermal mass."""

    zone_id: str
    floor_area_m2: float
    volume_m3: float
    h_ext_to_mass_w_k: float
    h_mass_to_air_w_k: float
    h_glazing_w_k: float
    solar_gain_to_air_m2: float
    solar_gain_to_mass_m2: float
    air_capacitance_j_k: float
    mass_capacitance_j_k: float
    internal_gains_w: float = 0.0
    infiltration_ach: float = 0.5
    is_conditioned: bool = False
    cooling_setpoint_degc: float | None = None
    max_cooling_capacity_w: float = 0.0


@dataclass(frozen=True)
class MultiNodeHourlyState:
    timestamp_iso: str
    indoor_air_degc: float
    envelope_mass_degc: float
    indoor_humidity_ratio_kg_kg: float
    sensible_cooling_w: float
    sensible_cooling_kwh: float
    total_ach: float


@dataclass(frozen=True)
class MultiNodeSimulationResult:
    zone_id: str
    model_type: str
    is_conditioned: bool
    hourly: tuple[MultiNodeHourlyState, ...]
    peak_indoor_degc: float
    mean_indoor_degc: float
    total_cooling_kwh: float | None
    assumptions: tuple[str, ...]
    limitations: tuple[str, ...]


def simulate_multinode_rc_zone(
    params: MultiNodeRCParams,
    inputs: list[RCHourlyInput],
    *,
    initial_air_degc: float = 26.0,
    initial_mass_degc: float = 26.0,
    initial_humidity_ratio_kg_kg: float = 0.012,
    dt_s: float = 3600.0,
) -> MultiNodeSimulationResult:
    """Deterministic implicit 2R2C solver suited for heavy RCC Dhaka construction."""
    if not inputs:
        raise ValueError("inputs must not be empty")
    if params.air_capacitance_j_k <= 0.0 or params.mass_capacitance_j_k <= 0.0 or params.volume_m3 <= 0.0:
        raise ValueError("Capacitances and volume_m3 must be positive")

    t_air = initial_air_degc
    t_mass = initial_mass_degc
    w_in = initial_humidity_ratio_kg_kg
    air_mass_kg = RHO_AIR_KG_M3 * params.volume_m3
    ca_dt = params.air_capacitance_j_k / dt_s
    cm_dt = params.mass_capacitance_j_k / dt_s

    states: list[MultiNodeHourlyState] = []
    total_cool_kwh = 0.0

    for step in inputs:
        total_ach = max(0.0, params.infiltration_ach + step.ventilation_ach)
        m_dot = air_mass_kg * (total_ach / 3600.0)
        h_vent = m_dot * CP_AIR_J_KGK
        h_air_ext = params.h_glazing_w_k + h_vent
        q_sol_air = max(0.0, step.solar_irradiance_w_m2) * params.solar_gain_to_air_m2
        q_sol_mass = max(0.0, step.solar_irradiance_w_m2) * params.solar_gain_to_mass_m2

        # 2x2 implicit linear system:
        # [ca_dt + h_air_ext + h_ma,  -h_ma] [T_air] = [ca_dt*T_air_prev + h_air_ext*T_out + q_sol_air + q_int - q_cool]
        # [-h_ma, cm_dt + h_em + h_ma] [T_mass] = [cm_dt*T_mass_prev + h_em*T_out + q_sol_mass]
        h_ma = params.h_mass_to_air_w_k
        h_em = params.h_ext_to_mass_w_k
        a11 = ca_dt + h_air_ext + h_ma
        a22 = cm_dt + h_em + h_ma
        rhs2 = cm_dt * t_mass + h_em * step.outdoor_dry_bulb_degc + q_sol_mass

        def _solve_pair(q_cool_w: float) -> tuple[float, float]:
            rhs1 = (
                ca_dt * t_air
                + h_air_ext * step.outdoor_dry_bulb_degc
                + q_sol_air
                + params.internal_gains_w
                - q_cool_w
            )
            det = a11 * a22 - h_ma * h_ma
            t_a_new = (rhs1 * a22 + h_ma * rhs2) / det
            t_m_new = (a11 * rhs2 + h_ma * rhs1) / det
            return t_a_new, t_m_new

        t_a_free, t_m_free = _solve_pair(0.0)
        q_cool_w = 0.0
        t_a_next, t_m_next = t_a_free, t_m_free

        if (
            params.is_conditioned
            and params.cooling_setpoint_degc is not None
            and params.max_cooling_capacity_w > 0.0
            and t_a_free > params.cooling_setpoint_degc
        ):
            # Exact linear sensitivity dT_air / dQ_cool = -a22 / det
            det = a11 * a22 - h_ma * h_ma
            q_req = (t_a_free - params.cooling_setpoint_degc) * (det / a22)
            q_cool_w = min(params.max_cooling_capacity_w, max(0.0, q_req))
            t_a_next, t_m_next = _solve_pair(q_cool_w)

        q_cool_kwh = (q_cool_w * (dt_s / 3600.0)) / 1000.0
        total_cool_kwh += q_cool_kwh

        m_over_dt = air_mass_kg / dt_s
        w_next = (
            m_over_dt * w_in
            + m_dot * step.outdoor_humidity_ratio_kg_kg
            + step.moisture_generation_kg_s
        ) / (m_over_dt + m_dot)

        t_air, t_mass = t_a_next, t_m_next
        w_in = max(0.0, w_next)
        states.append(
            MultiNodeHourlyState(
                timestamp_iso=step.timestamp_iso,
                indoor_air_degc=t_air,
                envelope_mass_degc=t_mass,
                indoor_humidity_ratio_kg_kg=w_in,
                sensible_cooling_w=q_cool_w if params.is_conditioned else 0.0,
                sensible_cooling_kwh=q_cool_kwh if params.is_conditioned else 0.0,
                total_ach=total_ach,
            )
        )

    temps = [s.indoor_air_degc for s in states]
    return MultiNodeSimulationResult(
        zone_id=params.zone_id,
        model_type="2R2C_air_mass",
        is_conditioned=params.is_conditioned,
        hourly=tuple(states),
        peak_indoor_degc=max(temps),
        mean_indoor_degc=sum(temps) / len(temps),
        total_cooling_kwh=total_cool_kwh if params.is_conditioned else None,
        assumptions=(
            "2R2C implicit Euler network separating fast air node from heavy RCC envelope mass",
            "Sensible-only cooling capacity; latent coil dehumidification not modeled",
        ),
        limitations=(
            "Latent load / dehumidification not modeled for conditioned spaces; sensible cooling only",
            "Single-zone boundary; inter-zone coupling requires multi-zone assembly",
        ),
    )
