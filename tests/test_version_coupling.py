import dataclasses
import pytest

from backend.services.run_store import RunStore
from engines.calibration import calibrate_rc_bayesian, evaluate_held_out_calibration, parse_sensor_csv
from engines.surrogates import train_rc_surrogate, verify_surrogate_with_physics
from engines.thermal_rc import (
    THERMAL_RC_ENGINE_VERSION,
    RCHourlyInput,
    RCZoneParams,
    humidity_ratio_from_rh,
    simulate_multinode_rc_zone,
)
from engines.surrogates.model import rc_params_to_multinode


def _dhaka_24h() -> list[RCHourlyInput]:
    w_out = humidity_ratio_from_rh(33.0, 65.0)
    return [
        RCHourlyInput(
            timestamp_iso=f"2025-05-15T{hr:02d}:00:00",
            outdoor_dry_bulb_degc=28.0 + (7.0 if 10 <= hr <= 17 else 0.0),
            outdoor_humidity_ratio_kg_kg=w_out,
            solar_irradiance_w_m2=800.0 if 9 <= hr <= 16 else 0.0,
        )
        for hr in range(24)
    ]


def test_2r2c_surrogate_and_stale_version_fallback():
    params = RCZoneParams("z", 100.0, 300.0, 300.0, 60.0, 7.0, 14_000_000.0)
    inputs = _dhaka_24h()
    model = train_rc_surrogate(params, inputs, n_samples=16, seed=42, rc_model_type="2R2C")
    assert model.provenance.rc_model_type == "2R2C"
    assert model.provenance.engine_version == THERMAL_RC_ENGINE_VERSION

    # Stale engine version forces Gate G3 re-check and fallback even if not top candidate
    res = verify_surrogate_with_physics(
        model,
        params,
        inputs,
        opaque_ua_w_k=300.0,
        solar_gain_factor_m2=7.0,
        infiltration_ach=0.5,
        is_top_candidate=False,
        expected_engine_version="9.9.9",
    )
    assert "STALE_ENGINE_VERSION" in res.triggers
    assert res.physics_rechecked is True
    assert res.used_fallback is True


def test_2r2c_calibration_and_stale_version_rejection():
    params = RCZoneParams("z", 100.0, 300.0, 300.0, 60.0, 7.0, 14_000_000.0)
    inputs = _dhaka_24h()
    sim2 = simulate_multinode_rc_zone(rc_params_to_multinode(params), inputs)
    csv_txt = "timestamp_iso,indoor_air_degc\n" + "\n".join(
        f"{s.timestamp_iso},{s.indoor_air_degc:.3f}" for s in sim2.hourly
    )
    ds = parse_sensor_csv(csv_txt)
    cal = calibrate_rc_bayesian(params, inputs, ds, train_end_idx=14, n_grid=3, rc_model_type="2R2C")
    assert cal.rc_model_type == "2R2C"
    assert cal.engine_version == THERMAL_RC_ENGINE_VERSION

    stale_cal = dataclasses.replace(cal, engine_version="0.0.1")
    with pytest.raises(ValueError, match="Stale calibration engine_version"):
        evaluate_held_out_calibration(params, stale_cal, inputs, ds, train_end_idx=14)

    flagged = evaluate_held_out_calibration(
        params, stale_cal, inputs, ds, train_end_idx=14, strict_version=False
    )
    assert "STALE_ENGINE_VERSION" in flagged.quality_flags


def test_run_store_stale_version_detection(tmp_path):
    store = RunStore(f"sqlite:///{(tmp_path / 'runs.db').as_posix()}")
    run = store.create_run(run_kind="thermal_rc", payload={"z": 1}, result={"ok": True})
    assert store.is_run_stale(run) is False
    stale = run.model_copy(update={"engine_versions": {"thermal_rc": "0.0.1"}})
    assert store.is_run_stale(stale) is True
