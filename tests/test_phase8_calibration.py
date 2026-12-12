import pytest

from backend.services.calibration_service import calibrate_and_evaluate_from_csv
from engines.calibration import parse_sensor_csv
from engines.thermal_rc import RCHourlyInput, RCZoneParams, humidity_ratio_from_rh, simulate_rc_zone


def _dhaka_24h() -> list[RCHourlyInput]:
    w_out = humidity_ratio_from_rh(33.0, 65.0)
    return [
        RCHourlyInput(
            timestamp_iso=f"2025-05-15T{hr:02d}:00:00",
            outdoor_dry_bulb_degc=27.5 + (8.0 if 10 <= hr <= 17 else 0.0),
            outdoor_humidity_ratio_kg_kg=w_out,
            solar_irradiance_w_m2=850.0 if 9 <= hr <= 16 else 0.0,
            ventilation_ach=1.0 if hr < 7 or hr > 20 else 0.0,
        )
        for hr in range(24)
    ]


def test_sensor_csv_validation_missingness_and_gaps():
    bad_csv = "timestamp_iso,indoor_air_degc\n2025-05-15T01:00:00,28.0\n2025-05-15T00:00:00,27.5\n"
    with pytest.raises(ValueError, match="Non-increasing"):
        parse_sensor_csv(bad_csv)

    csv_with_gap_and_missing = (
        "timestamp_iso,indoor_air_degc,relative_humidity_pct\n"
        "2025-05-15T00:00:00,27.0,70.0\n"
        "2025-05-15T01:00:00,,71.0\n"
        "2025-05-15T04:00:00,999.9,72.0\n"
        "2025-05-15T05:00:00,28.2,70.0\n"
    )
    ds = parse_sensor_csv(csv_with_gap_and_missing, sensor_id="s-dhaka")
    assert ds.gap_count == 1
    assert ds.missing_counts["indoor_air_degc"] == 2
    assert "TIME_GAP_DETECTED" in ds.quality_flags
    assert "MISSING_VALUES_PRESENT" in ds.quality_flags
    assert ds.records[1].indoor_air_degc is None
    assert ds.records[2].indoor_air_degc is None


def test_bayesian_calibration_convergence_and_held_out_evaluation():
    inputs = _dhaka_24h()
    # True building has higher UA (1.25x) and lower solar gain (0.7x) than mis-specified baseline
    true_params = RCZoneParams(
        zone_id="dhaka-room",
        floor_area_m2=80.0,
        volume_m3=240.0,
        opaque_ua_w_k=250.0 * 1.25,
        glazing_ua_w_k=50.0 * 1.25,
        solar_gain_factor_m2=8.0 * 0.7,
        thermal_capacitance_j_k=10_000_000.0,
        internal_gains_w=300.0,
        infiltration_ach=0.8,
        is_conditioned=False,
    )
    true_sim = simulate_rc_zone(true_params, inputs, initial_temp_degc=26.0)

    # Generate synthetic sensor CSV with one missing row (no interpolation)
    lines = ["timestamp_iso,indoor_air_degc"]
    for idx, st in enumerate(true_sim.hourly):
        val = "" if idx == 5 else f"{st.indoor_air_degc:.3f}"
        lines.append(f"{st.timestamp_iso},{val}")
    csv_text = "\n".join(lines)

    mis_specified_base = RCZoneParams(
        zone_id="dhaka-room",
        floor_area_m2=80.0,
        volume_m3=240.0,
        opaque_ua_w_k=250.0,
        glazing_ua_w_k=50.0,
        solar_gain_factor_m2=8.0,
        thermal_capacitance_j_k=10_000_000.0,
        internal_gains_w=300.0,
        infiltration_ach=0.4,
        is_conditioned=False,
    )

    report = calibrate_and_evaluate_from_csv(
        csv_text=csv_text,
        sensor_id="dhaka-sensor-1",
        base_params=mis_specified_base,
        hourly_inputs=inputs,
        train_end_idx=14,
        n_grid=5,
        initial_temp_degc=26.0,
    )
    assert report.n_observations_used == 13  # 14 train hours minus 1 missing row
    assert report.held_out.n_held_out_obs == 10
    assert report.held_out.rmse_degc < report.held_out.baseline_rmse_degc
    assert report.held_out.skill_improvement_pct > 0.0
    assert 0.0 <= report.held_out.coverage_80_frac <= 1.0
    assert report.held_out.coverage_80_pct == pytest.approx(report.held_out.coverage_80_frac * 100.0)
    for post in report.posteriors:
        assert post.posterior_p10 <= post.posterior_p90
        assert post.posterior_p10 - 1e-4 <= post.posterior_mean <= post.posterior_p90 + 1e-4
