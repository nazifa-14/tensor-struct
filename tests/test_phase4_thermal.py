import math

from backend.schemas.thermal import RCZoneInputSchema
from backend.services.thermal_service import run_zone_thermal_assessment
from engines.comfort import compute_adaptive_comfort_ashrae55, compute_setpoint_comfort
from engines.thermal_rc import (
    RCHourlyInput,
    RCZoneParams,
    ashrae140_case600_hook,
    compare_against_reference,
    humidity_ratio_from_rh,
    simulate_rc_zone,
)


def _sample_inputs() -> list[RCHourlyInput]:
    w_out = humidity_ratio_from_rh(34.0, 65.0)
    return [
        RCHourlyInput(
            timestamp_iso=f"2025-05-15T{hr:02d}:00:00",
            outdoor_dry_bulb_degc=28.0 + (7.0 if 10 <= hr <= 17 else 0.0),
            outdoor_humidity_ratio_kg_kg=w_out,
            solar_irradiance_w_m2=800.0 if 9 <= hr <= 16 else 0.0,
            ventilation_ach=2.0 if hr < 8 or hr > 19 else 0.0,
            moisture_generation_kg_s=0.0001,
        )
        for hr in range(24)
    ]


def test_free_running_vs_conditioned_honesty():
    inputs = _sample_inputs()
    free_params = RCZoneParams(
        zone_id="z-free",
        floor_area_m2=50.0,
        volume_m3=150.0,
        opaque_ua_w_k=60.0,
        glazing_ua_w_k=25.0,
        solar_gain_factor_m2=4.0,
        thermal_capacitance_j_k=8_000_000.0,
        internal_gains_w=300.0,
        is_conditioned=False,
    )
    free_res = simulate_rc_zone(free_params, inputs, initial_temp_degc=28.0)
    assert free_res.is_conditioned is False
    assert free_res.total_cooling_kwh is None
    assert all(s.sensible_cooling_w == 0.0 for s in free_res.hourly)

    cond_params = RCZoneParams(
        zone_id="z-cond",
        floor_area_m2=50.0,
        volume_m3=150.0,
        opaque_ua_w_k=60.0,
        glazing_ua_w_k=25.0,
        solar_gain_factor_m2=4.0,
        thermal_capacitance_j_k=8_000_000.0,
        internal_gains_w=300.0,
        is_conditioned=True,
        cooling_setpoint_degc=25.0,
        max_cooling_capacity_w=6000.0,
    )
    cond_res = simulate_rc_zone(cond_params, inputs, initial_temp_degc=26.0)
    assert cond_res.is_conditioned is True
    assert cond_res.total_cooling_kwh is not None and cond_res.total_cooling_kwh > 0.0
    assert cond_res.peak_indoor_degc < free_res.peak_indoor_degc


def test_moisture_and_comfort_metrics():
    w_ratio = humidity_ratio_from_rh(30.0, 70.0)
    assert math.isclose(w_ratio, 0.0188, rel_tol=0.05)

    adaptive = compute_adaptive_comfort_ashrae55([30.0, 32.0, 34.0], [28.0, 31.5, 34.0])
    assert adaptive.exceedance_hours == 2
    assert adaptive.degree_hours_overheat_k_delta > 0.0

    sp = compute_setpoint_comfort([25.0, 25.4, 26.2], setpoint_degc=25.0, deadband_k_delta=0.5)
    assert sp.unmet_hours == 1
    assert math.isclose(sp.peak_deviation_k_delta, 0.7)


def test_ashrae140_reference_hook_and_backend_service():
    params, inputs, benchmark = ashrae140_case600_hook()
    sim = simulate_rc_zone(params, inputs, initial_temp_degc=24.0)
    comp = compare_against_reference(sim, benchmark)
    assert comp.within_tolerance is True

    summary = run_zone_thermal_assessment(
        RCZoneInputSchema(
            zone_id="dhaka-apt-1",
            floor_area_m2=45.0,
            volume_m3=135.0,
            opaque_ua_w_k=55.0,
            glazing_ua_w_k=22.0,
            solar_gain_factor_m2=3.5,
            thermal_capacitance_j_k=7_000_000.0,
            is_conditioned=False,
        ),
        _sample_inputs(),
    )
    assert summary.total_cooling_kwh is None
    assert summary.adaptive_exceedance_hours is not None
    assert summary.setpoint_unmet_hours is None
