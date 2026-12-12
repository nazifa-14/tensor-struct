import json
import math
from pathlib import Path

from backend.services.calibration_service import calibrate_and_evaluate_from_csv
from engines.comfort import compute_adaptive_comfort_ashrae55
from engines.floorplan_cv import evaluate_floorplan_against_ground_truth, parse_occupancy_grid_geometry
from engines.interventions import CostBandBDT
from engines.site import compute_wind_stack_ach
from engines.thermal_rc import RCHourlyInput, RCZoneParams, humidity_ratio_from_rh
from engines.uncertainty import UncertaintyConfig, run_monte_carlo_uncertainty

ROOT = Path(__file__).resolve().parents[1]


def test_analytic_wind_stack_ach():
    # Pure wind (isothermal indoor == outdoor -> stack term is 0)
    v_m3 = 150.0
    a_m2 = 4.0
    u_ms = 2.0
    ach_wind = compute_wind_stack_ach(
        zone_volume_m3=v_m3,
        opening_area_m2=a_m2,
        wind_speed_m_s=u_ms,
        indoor_degc=30.0,
        outdoor_degc=30.0,
        window_open_frac=1.0,
    )
    expected_wind = (0.35 * a_m2 * u_ms * 3600.0) / v_m3
    assert math.isclose(ach_wind, expected_wind, rel_tol=1e-9)

    # Pure stack (wind == 0)
    ach_stack = compute_wind_stack_ach(
        zone_volume_m3=v_m3,
        opening_area_m2=a_m2,
        wind_speed_m_s=0.0,
        indoor_degc=32.0,
        outdoor_degc=26.0,
        stack_height_m=2.0,
        window_open_frac=1.0,
        discharge_coeff=0.65,
    )
    t_avg_k = 273.15 + 29.0
    expected_stack = (0.65 * a_m2 * math.sqrt(2.0 * 9.81 * 2.0 * 6.0 / t_avg_k) * 3600.0) / v_m3
    assert math.isclose(ach_stack, expected_stack, rel_tol=1e-9)


def test_occupant_window_open_frac_in_uncertainty():
    w_out = humidity_ratio_from_rh(30.0, 65.0)
    inputs = [
        RCHourlyInput(
            timestamp_iso=f"2025-05-15T{hr:02d}:00:00",
            outdoor_dry_bulb_degc=26.0,
            outdoor_humidity_ratio_kg_kg=w_out,
            solar_irradiance_w_m2=500.0 if 9 <= hr <= 15 else 0.0,
            ventilation_ach=3.0,
        )
        for hr in range(24)
    ]
    params = RCZoneParams("z", 100.0, 300.0, 250.0, 50.0, 6.0, 12_000_000.0)
    mc = run_monte_carlo_uncertainty(
        params,
        inputs,
        CostBandBDT(1000.0, 1200.0, 1500.0),
        n_samples=20,
        seed=42,
        config=UncertaintyConfig(
            ua_scale_bounds=(1.0, 1.0, 1.0),
            solar_gain_scale_bounds=(1.0, 1.0, 1.0),
            infiltration_ach_bounds=(0.5, 0.5, 0.5),
            window_open_frac_bounds=(0.1, 0.5, 1.0),
        ),
    )
    assert mc.peak_indoor_degc.spread_p90_p10 > 0.0
    assert any("window_open_frac" in a for a in mc.distribution_assumptions)


def test_comfort_setpoint_fallback_above_33_5_degc():
    res = compute_adaptive_comfort_ashrae55(
        [34.5, 35.5], [29.5, 30.5], fallback_setpoint_degc=28.0
    )
    assert res.outside_applicability_range is True
    assert res.applicability_flag == "ASHRAE55_EXCEEDS_33_5_DEGC_SETPOINT_FALLBACK"
    assert res.fallback_setpoint_result is not None
    assert res.fallback_setpoint_result.setpoint_degc == 28.0
    assert res.fallback_setpoint_result.unmet_hours == 2


def test_realistic_dhaka_sensor_calibration_and_held_out_floorplans():
    csv_text = (ROOT / "data" / "samples" / "dhaka_apartment_sensor_log.csv").read_text(encoding="utf-8")
    w_out = humidity_ratio_from_rh(32.0, 65.0)
    inputs = [
        RCHourlyInput(
            timestamp_iso=f"2025-05-15T{hr:02d}:00:00",
            outdoor_dry_bulb_degc=27.5 + (7.5 if 9 <= hr <= 17 else 0.0),
            outdoor_humidity_ratio_kg_kg=w_out,
            solar_irradiance_w_m2=820.0 if 8 <= hr <= 16 else 0.0,
            ventilation_ach=1.2 if hr < 7 or hr > 20 else 0.0,
        )
        for hr in range(24)
    ]
    params = RCZoneParams("dhaka-field-sample", 90.0, 270.0, 280.0, 55.0, 6.5, 14_000_000.0, internal_gains_w=300.0)
    report = calibrate_and_evaluate_from_csv(
        csv_text=csv_text,
        sensor_id="dhaka-apt-logger-01",
        base_params=params,
        hourly_inputs=inputs,
        train_end_idx=14,
        n_grid=5,
        source="dhaka_apartment_sensor_log.csv",
    )
    assert report.n_observations_used == 13  # 14 train hours minus 1 missing row
    assert "MISSING_VALUES_PRESENT" in report.quality_flags
    assert report.held_out.n_held_out_obs == 9  # 10 held-out hours minus 1 sentinel (999.9)
    assert report.held_out.cvrmse_pct < 15.0

    # Held-out floor-plan suite evaluation
    suite = json.loads((ROOT / "data" / "samples" / "held_out_floorplans.v1.json").read_text(encoding="utf-8"))
    assert len(suite["plans"]) == 3
    for plan in suite["plans"]:
        ext = parse_occupancy_grid_geometry(
            plan["grid"],
            extraction_id=plan["plan_id"],
            px_per_m=plan["px_per_m"],
            cell_px=plan["cell_px"],
        )
        ev = evaluate_floorplan_against_ground_truth(ext, plan["ground_truth_areas_m2"])
        assert math.isclose(ev.room_recall_frac, 1.0)
        assert ev.area_mae_m2 == 0.0
