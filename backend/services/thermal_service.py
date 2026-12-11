from backend.schemas.common import UncertaintyMetadata
from backend.schemas.thermal import RCZoneInputSchema, ThermalSimulationSummarySchema
from engines.comfort import compute_adaptive_comfort_ashrae55, compute_setpoint_comfort
from engines.thermal_rc import RCHourlyInput, RCZoneParams, simulate_rc_zone


def run_zone_thermal_assessment(
    zone: RCZoneInputSchema,
    inputs: list[RCHourlyInput],
    *,
    initial_temp_degc: float = 26.0,
) -> ThermalSimulationSummarySchema:
    params = RCZoneParams(
        zone_id=zone.zone_id,
        floor_area_m2=zone.floor_area_m2,
        volume_m3=zone.volume_m3,
        opaque_ua_w_k=zone.opaque_ua_w_k,
        glazing_ua_w_k=zone.glazing_ua_w_k,
        solar_gain_factor_m2=zone.solar_gain_factor_m2,
        thermal_capacitance_j_k=zone.thermal_capacitance_j_k,
        internal_gains_w=zone.internal_gains_w,
        infiltration_ach=zone.infiltration_ach,
        is_conditioned=zone.is_conditioned,
        cooling_setpoint_degc=zone.cooling_setpoint_degc,
        max_cooling_capacity_w=zone.max_cooling_capacity_w,
    )
    sim = simulate_rc_zone(params, inputs, initial_temp_degc=initial_temp_degc)
    indoor_temps = [s.indoor_air_degc for s in sim.hourly]
    outdoor_temps = [i.outdoor_dry_bulb_degc for i in inputs]

    adaptive_hrs = None
    adaptive_pct = None
    unmet_hrs = None
    unmet_pct = None

    if not zone.is_conditioned:
        adaptive = compute_adaptive_comfort_ashrae55(outdoor_temps, indoor_temps)
        adaptive_hrs = adaptive.exceedance_hours
        adaptive_pct = adaptive.exceedance_pct
    elif zone.cooling_setpoint_degc is not None:
        sp = compute_setpoint_comfort(indoor_temps, setpoint_degc=zone.cooling_setpoint_degc)
        unmet_hrs = sp.unmet_hours
        unmet_pct = sp.unmet_pct

    return ThermalSimulationSummarySchema(
        zone_id=sim.zone_id,
        is_conditioned=sim.is_conditioned,
        peak_indoor_degc=sim.peak_indoor_degc,
        mean_indoor_degc=sim.mean_indoor_degc,
        total_cooling_kwh=sim.total_cooling_kwh,
        adaptive_exceedance_hours=adaptive_hrs,
        adaptive_exceedance_pct=adaptive_pct,
        setpoint_unmet_hours=unmet_hrs,
        setpoint_unmet_pct=unmet_pct,
        uncertainty=UncertaintyMetadata(
            confidence_score=0.78,
            assumptions=list(sim.assumptions),
            data_source="thermal_rc_1r1c",
        ),
        limitations=list(sim.limitations),
    )
