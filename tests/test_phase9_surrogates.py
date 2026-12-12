from backend.services.surrogate_service import train_and_verify_surrogate
from engines.surrogates import train_rc_surrogate, verify_surrogate_with_physics
from engines.thermal_rc import RCHourlyInput, RCZoneParams, humidity_ratio_from_rh


def _base_params() -> RCZoneParams:
    return RCZoneParams(
        zone_id="dhaka-surr",
        floor_area_m2=100.0,
        volume_m3=300.0,
        opaque_ua_w_k=300.0,
        glazing_ua_w_k=60.0,
        solar_gain_factor_m2=7.0,
        thermal_capacitance_j_k=14_000_000.0,
        internal_gains_w=350.0,
        infiltration_ach=0.5,
        is_conditioned=False,
    )


def _dhaka_24h() -> list[RCHourlyInput]:
    w_out = humidity_ratio_from_rh(34.0, 62.0)
    return [
        RCHourlyInput(
            timestamp_iso=f"2025-05-15T{hr:02d}:00:00",
            outdoor_dry_bulb_degc=28.0 + (7.5 if 10 <= hr <= 17 else 0.0),
            outdoor_humidity_ratio_kg_kg=w_out,
            solar_irradiance_w_m2=850.0 if 9 <= hr <= 16 else 0.0,
            ventilation_ach=1.0 if hr < 7 or hr > 20 else 0.0,
        )
        for hr in range(24)
    ]


def test_surrogate_fit_reproducibility_and_in_domain_prediction():
    params = _base_params()
    inputs = _dhaka_24h()
    m1 = train_rc_surrogate(params, inputs, n_samples=24, seed=42)
    m2 = train_rc_surrogate(params, inputs, n_samples=24, seed=42)
    assert m1.weights == m2.weights
    assert m1.provenance.train_rmse_k_delta < 0.5

    pred = m1.predict(
        opaque_ua_w_k=300.0,
        solar_gain_factor_m2=7.0,
        infiltration_ach=0.5,
        outdoor_temp_offset_k_delta=1.0,
    )
    assert pred.is_out_of_domain is False
    assert pred.domain_violations == ()
    assert pred.interval_p10_degc <= pred.predicted_peak_degc <= pred.interval_p90_degc


def test_out_of_domain_triggers_mandatory_physics_fallback():
    params = _base_params()
    inputs = _dhaka_24h()
    model = train_rc_surrogate(params, inputs, n_samples=20, seed=42)

    # Extreme out-of-domain UA and outdoor temp offset -> even if is_top_candidate=False, Gate G3 must re-check
    res = verify_surrogate_with_physics(
        model,
        params,
        inputs,
        opaque_ua_w_k=900.0,
        solar_gain_factor_m2=15.0,
        infiltration_ach=0.5,
        outdoor_temp_offset_k_delta=6.0,
        is_top_candidate=False,
    )
    assert res.surrogate_prediction.is_out_of_domain is True
    assert "OUT_OF_DOMAIN" in res.triggers
    assert res.physics_rechecked is True
    assert res.used_fallback is True
    assert res.physics_peak_degc is not None
    assert res.final_peak_degc == res.physics_peak_degc
    assert res.scenario_tag == "scenario_not_forecast"


def test_gate_g3_top_candidate_and_backend_service():
    res = train_and_verify_surrogate(
        base_params=_base_params(),
        base_inputs=_dhaka_24h(),
        opaque_ua_w_k=280.0,
        solar_gain_factor_m2=5.5,
        infiltration_ach=0.6,
        outdoor_temp_offset_k_delta=1.5,
        is_top_candidate=True,
    )
    assert res.is_scenario is True
    assert res.scenario_tag == "scenario_not_forecast"
    assert res.physics_rechecked is True
    assert "TOP_CANDIDATE_RECHECK" in res.triggers
    assert res.physics_peak_degc is not None
    assert res.final_peak_degc == res.physics_peak_degc
    assert res.surrogate_error_k_delta is not None
