from backend.schemas.common import CostRangeBDT
from backend.services.uncertainty_service import (
    evaluate_design_sensitivity,
    evaluate_design_uncertainty,
)
from engines.interventions import CostBandBDT
from engines.sensitivity import run_morris_sensitivity
from engines.thermal_rc import RCHourlyInput, RCZoneParams, humidity_ratio_from_rh
from engines.uncertainty import run_monte_carlo_uncertainty


def _base_params(is_conditioned: bool = False) -> RCZoneParams:
    return RCZoneParams(
        zone_id="dhaka-apt-mc",
        floor_area_m2=100.0,
        volume_m3=300.0,
        opaque_ua_w_k=300.0,
        glazing_ua_w_k=60.0,
        solar_gain_factor_m2=7.0,
        thermal_capacitance_j_k=14_000_000.0,
        internal_gains_w=350.0,
        infiltration_ach=0.5,
        is_conditioned=is_conditioned,
        cooling_setpoint_degc=25.0 if is_conditioned else None,
        max_cooling_capacity_w=8000.0 if is_conditioned else 0.0,
    )


def _dhaka_inputs() -> list[RCHourlyInput]:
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


def test_monte_carlo_seeded_reproducibility_and_bounds():
    params = _base_params(is_conditioned=False)
    inputs = _dhaka_inputs()
    cost = CostBandBDT(28500.0, 32000.0, 36500.0)

    r1 = run_monte_carlo_uncertainty(params, inputs, cost, n_samples=25, seed=123)
    r2 = run_monte_carlo_uncertainty(params, inputs, cost, n_samples=25, seed=123)
    assert r1 == r2
    assert r1.is_scenario is True
    assert r1.scenario_tag == "scenario_not_forecast"
    assert r1.cooling_kwh is None
    assert r1.exceedance_hours is not None
    assert len(r1.distribution_assumptions) >= 1

    for q in (r1.peak_indoor_degc, r1.cost_bdt):
        assert q.min_val <= q.p10 <= q.p50 <= q.p90 <= q.max_val
        assert q.spread_p90_p10 == q.p90 - q.p10


def test_morris_sensitivity_rankings_and_reproducibility():
    params = _base_params()
    inputs = _dhaka_inputs()

    s1 = run_morris_sensitivity(params, inputs, n_trajectories=5, seed=99)
    s2 = run_morris_sensitivity(params, inputs, n_trajectories=5, seed=99)
    assert s1 == s2
    assert s1.is_scenario is True
    assert s1.scenario_tag == "scenario_not_forecast"
    assert [r.rank for r in s1.rankings] == list(range(1, len(s1.rankings) + 1))
    mus = [r.mu_abs_k_delta for r in s1.rankings]
    assert mus == sorted(mus, reverse=True)
    assert all(m >= 0.0 for m in mus)


def test_uncertainty_and_sensitivity_backend_services():
    mc_schema = evaluate_design_uncertainty(
        design_id="cool-roof-bundle",
        base_params=_base_params(is_conditioned=True),
        base_inputs=_dhaka_inputs(),
        cost_range=CostRangeBDT(min_bdt=28500.0, likely_bdt=32000.0, max_bdt=36500.0),
        n_samples=20,
        seed=42,
    )
    assert mc_schema.is_scenario is True
    assert mc_schema.scenario_tag == "scenario_not_forecast"
    assert mc_schema.cooling_kwh is not None
    assert mc_schema.exceedance_hours is None

    sens_schema = evaluate_design_sensitivity(
        design_id="cool-roof-bundle",
        base_params=_base_params(is_conditioned=False),
        base_inputs=_dhaka_inputs(),
        n_trajectories=4,
        seed=42,
    )
    assert sens_schema.is_scenario is True
    assert len(sens_schema.rankings) == 5
