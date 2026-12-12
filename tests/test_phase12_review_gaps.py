import math

from backend.services.calibration_service import calibrate_and_evaluate_from_csv
from backend.services.optimization_service import evaluate_robust_catalog_bundles
from engines.comfort import compute_adaptive_comfort_ashrae55
from engines.floorplan_cv import (
    evaluate_floorplan_against_ground_truth,
    parse_occupancy_grid_geometry,
)
from engines.interventions import BuildingContextForIntervention
from engines.optimization import OptimizationConstraints
from engines.site import compute_wind_stack_ach
from engines.thermal_rc import RCHourlyInput, RCZoneParams, humidity_ratio_from_rh, simulate_rc_zone


def test_ashrae55_applicability_range_flags():
    hot = compute_adaptive_comfort_ashrae55([35.0, 36.0], [31.0, 32.0])
    assert hot.outside_applicability_range is True
    assert hot.applicability_flag == "ASHRAE55_EXCEEDS_33_5_DEGC_SETPOINT_FALLBACK"

    cold = compute_adaptive_comfort_ashrae55([8.0, 9.0], [20.0, 21.0])
    assert cold.outside_applicability_range is True

    ok = compute_adaptive_comfort_ashrae55([26.0, 28.0], [27.0, 28.0])
    assert ok.outside_applicability_range is False
    assert ok.applicability_flag is None


def test_wind_stack_ventilation_and_occupant_window_frac():
    ach_open = compute_wind_stack_ach(
        zone_volume_m3=150.0,
        opening_area_m2=4.0,
        wind_speed_m_s=2.5,
        indoor_degc=30.0,
        outdoor_degc=26.0,
        window_open_frac=1.0,
    )
    ach_half = compute_wind_stack_ach(
        zone_volume_m3=150.0,
        opening_area_m2=4.0,
        wind_speed_m_s=2.5,
        indoor_degc=30.0,
        outdoor_degc=26.0,
        window_open_frac=0.5,
    )
    ach_closed = compute_wind_stack_ach(
        zone_volume_m3=150.0,
        opening_area_m2=4.0,
        wind_speed_m_s=2.5,
        indoor_degc=30.0,
        outdoor_degc=26.0,
        window_open_frac=0.0,
    )
    assert ach_open > ach_half > 0.0
    assert ach_closed == 0.0


def test_percentile_robust_mode_and_held_out_guideline14_metrics():
    w_out = humidity_ratio_from_rh(33.0, 65.0)
    inputs = [
        RCHourlyInput(
            timestamp_iso=f"2025-05-15T{hr:02d}:00:00",
            outdoor_dry_bulb_degc=28.0 + (7.0 if 10 <= hr <= 17 else 0.0),
            outdoor_humidity_ratio_kg_kg=w_out,
            solar_irradiance_w_m2=800.0 if 9 <= hr <= 16 else 0.0,
        )
        for hr in range(24)
    ]
    params = RCZoneParams("z", 100.0, 300.0, 300.0, 60.0, 7.0, 14_000_000.0)
    ctx = BuildingContextForIntervention("apartment", 100.0, 120.0, 20.0, 2.2, 2.9, True)
    robust = evaluate_robust_catalog_bundles(
        material_id_bundles=[[], ["cool-roof-elastomeric-coat"]],
        base_params=params,
        base_inputs=inputs,
        ctx=ctx,
        scenario_deltas_k_delta=[0.0, 1.5, 3.0],
        constraints=OptimizationConstraints(budget_bdt=100_000.0),
        mode="percentile",
    )
    assert len(robust) == 2
    assert robust[0].p90_peak_degc <= robust[0].worst_case_peak_degc
    assert robust[0].p90_peak_degc <= robust[1].p90_peak_degc

    sim = simulate_rc_zone(params, inputs)
    csv_txt = "timestamp_iso,indoor_air_degc\n" + "\n".join(
        f"{s.timestamp_iso},{s.indoor_air_degc:.3f}" for s in sim.hourly
    )
    cal = calibrate_and_evaluate_from_csv(
        csv_text=csv_txt,
        sensor_id="s1",
        base_params=params,
        hourly_inputs=inputs,
        train_end_idx=14,
    )
    assert cal.held_out.cvrmse_pct < 5.0
    assert abs(cal.held_out.nmbe_pct) < 5.0


def test_occupancy_grid_parser_and_ground_truth_eval():
    grid = [["R1", "R1", "R2"], ["R1", "R1", "R2"]]
    ext = parse_occupancy_grid_geometry(grid, px_per_m=20.0, cell_px=20.0)
    ev = evaluate_floorplan_against_ground_truth(ext, {"R1": 4.0, "R2": 2.0})
    assert math.isclose(ev.room_recall_frac, 1.0)
    assert math.isclose(ev.area_mae_m2, 0.0)
