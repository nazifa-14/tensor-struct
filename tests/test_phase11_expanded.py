import math
from pathlib import Path

import pytest

from backend.app import main as app_main
from backend.schemas.runs import RunSubmitRequestSchema
from backend.services.run_store import LocalJobQueue, RunStore
from engines.calibration import calibrate_rc_bayesian, parse_sensor_csv
from engines.floorplan_cv import build_geometry_proposal_from_floorplan, extract_floorplan_from_grid
from engines.geometry import confirm_building_geometry
from engines.interventions import BuildingContextForIntervention, CostBandBDT, InterventionCandidate
from engines.optimization import OptimizationConstraints, enumerate_portfolios, extract_pareto_frontier, nsga2_optimize
from engines.surrogates import train_rc_surrogate, verify_surrogate_with_physics
from engines.thermal_rc import (
    MultiNodeRCParams,
    RCHourlyInput,
    RCZoneParams,
    humidity_ratio_from_rh,
    run_g1_benchmark_file,
    simulate_multinode_rc_zone,
    simulate_rc_zone,
)
from engines.uncertainty import run_monte_carlo_uncertainty

ROOT = Path(__file__).resolve().parents[1]


def _dhaka_24h() -> list[RCHourlyInput]:
    w_out = humidity_ratio_from_rh(33.0, 65.0)
    return [
        RCHourlyInput(
            timestamp_iso=f"2025-05-15T{hr:02d}:00:00",
            outdoor_dry_bulb_degc=28.0 + (7.0 if 10 <= hr <= 17 else 0.0),
            outdoor_humidity_ratio_kg_kg=w_out,
            solar_irradiance_w_m2=800.0 if 9 <= hr <= 16 else 0.0,
            ventilation_ach=1.0 if hr < 7 or hr > 20 else 0.0,
        )
        for hr in range(24)
    ]


def test_g1_golden_benchmark_and_multinode_rc():
    report = run_g1_benchmark_file(ROOT / "data" / "benchmarks" / "ashrae140_case600_dhaka.json")
    assert report.gate_g1_passed is True
    assert report.cvrmse_pct <= 30.0
    assert abs(report.nmbe_pct) <= 10.0

    mn_params = MultiNodeRCParams(
        zone_id="dhaka-rcc-2r2c",
        floor_area_m2=80.0,
        volume_m3=240.0,
        h_ext_to_mass_w_k=200.0,
        h_mass_to_air_w_k=450.0,
        h_glazing_w_k=55.0,
        solar_gain_to_air_m2=1.5,
        solar_gain_to_mass_m2=4.5,
        air_capacitance_j_k=600_000.0,
        mass_capacitance_j_k=18_000_000.0,
        internal_gains_w=300.0,
        is_conditioned=False,
    )
    res = simulate_multinode_rc_zone(mn_params, _dhaka_24h())
    assert res.model_type == "2R2C_air_mass"
    assert res.total_cooling_kwh is None
    assert len(res.hourly) == 24


@pytest.mark.parametrize("t_out,w_out", [(25.0, 0.010), (32.0, 0.016), (38.0, 0.020)])
def test_a_energy_and_moisture_conservation(t_out: float, w_out: float):
    """(a) Steady-state isothermal/zero-gain input preserves energy & moisture equilibrium."""
    params = RCZoneParams(
        zone_id="eq",
        floor_area_m2=50.0,
        volume_m3=150.0,
        opaque_ua_w_k=100.0,
        glazing_ua_w_k=20.0,
        solar_gain_factor_m2=0.0,
        thermal_capacitance_j_k=5_000_000.0,
        internal_gains_w=0.0,
        infiltration_ach=0.5,
        is_conditioned=False,
    )
    steady = [
        RCHourlyInput(
            timestamp_iso=f"2025-05-15T{hr:02d}:00:00",
            outdoor_dry_bulb_degc=t_out,
            outdoor_humidity_ratio_kg_kg=w_out,
            solar_irradiance_w_m2=0.0,
            ventilation_ach=0.5,
            moisture_generation_kg_s=0.0,
        )
        for hr in range(24)
    ]
    res = simulate_rc_zone(params, steady, initial_temp_degc=t_out, initial_humidity_ratio_kg_kg=w_out)
    assert math.isclose(res.hourly[-1].indoor_air_degc, t_out, abs_tol=1e-6)
    assert math.isclose(res.hourly[-1].indoor_humidity_ratio_kg_kg, w_out, abs_tol=1e-8)


def test_b_seed_determinism():
    params = RCZoneParams("z", 100.0, 300.0, 300.0, 60.0, 7.0, 14_000_000.0)
    inputs = _dhaka_24h()
    mc1 = run_monte_carlo_uncertainty(params, inputs, CostBandBDT(100.0, 200.0, 300.0), n_samples=15, seed=77)
    mc2 = run_monte_carlo_uncertainty(params, inputs, CostBandBDT(100.0, 200.0, 300.0), n_samples=15, seed=77)
    assert mc1 == mc2


def test_c_d_e_f_core_invariants():
    params = RCZoneParams("z", 100.0, 300.0, 300.0, 60.0, 7.0, 14_000_000.0)
    inputs = _dhaka_24h()
    ctx = BuildingContextForIntervention("apartment", 100.0, 120.0, 20.0, 2.2, 2.9, True)
    cands = [
        InterventionCandidate("c1", "Cool", "reflective_coating", ("roof",), ("apartment",), CostBandBDT(200, 300, 400), solar_gain_reduction_frac=0.3),
        InterventionCandidate("c2", "Shade", "solar_shading", ("window",), ("apartment",), CostBandBDT(400, 500, 600), solar_gain_reduction_frac=0.2),
    ]
    cons = OptimizationConstraints(budget_bdt=100_000.0)
    enum_res = enumerate_portfolios(params, inputs, ctx, cands, cons)
    nsga = nsga2_optimize(params, inputs, ctx, cands, cons, population_size=12, generations=6, seed=42)
    assert {p.bundle_ids for p in extract_pareto_frontier(enum_res.feasible)} == {p.bundle_ids for p in nsga}

    # (d) Surrogate vs physics
    surr = train_rc_surrogate(params, inputs, n_samples=16, seed=42)
    ver = verify_surrogate_with_physics(surr, params, inputs, opaque_ua_w_k=300.0, solar_gain_factor_m2=7.0, infiltration_ach=0.5, is_top_candidate=True)
    assert ver.physics_rechecked and ver.final_peak_degc == ver.physics_peak_degc

    # (e) Synthetic parameter recovery for calibration
    true_p = RCZoneParams("z", 100.0, 300.0, 300.0 * 1.2, 60.0 * 1.2, 7.0 * 0.8, 14_000_000.0, infiltration_ach=0.6)
    true_sim = simulate_rc_zone(true_p, inputs)
    csv_txt = "timestamp_iso,indoor_air_degc\n" + "\n".join(f"{s.timestamp_iso},{s.indoor_air_degc:.3f}" for s in true_sim.hourly)
    cal = calibrate_rc_bayesian(params, inputs, parse_sensor_csv(csv_txt), train_end_idx=16, n_grid=5)
    assert cal.train_rmse_k_delta < 0.5

    # (f) Unconfirmed CV draft cannot create ConfirmedBuildingGeometry
    ext = extract_floorplan_from_grid([["R1", "R1"], ["R1", "R1"]], px_per_m=20.0)
    prop = build_geometry_proposal_from_floorplan(ext, proposal_id="p1", building_name="B", archetype="apartment")
    with pytest.raises(ValueError, match="explicitly confirmed"):
        confirm_building_geometry(prop, building_id="b1")


def test_run_store_api_and_local_queue(tmp_path, monkeypatch):
    store = RunStore(f"sqlite:///{(tmp_path / 'runs.db').as_posix()}")
    monkeypatch.setattr(app_main, "_default_store", store)

    created = app_main.create_stored_run(
        RunSubmitRequestSchema(run_kind="thermal_rc", seed=42, payload={"zone": "z1"})
    )
    assert created.is_scenario is True
    assert created.scenario_tag == "scenario_not_forecast"
    assert len(created.input_sha256) == 64

    fetched = app_main.get_stored_run(created.run_id)
    assert fetched.run_id == created.run_id
    assert len(app_main.list_stored_runs()) == 1

    queue = LocalJobQueue(store)
    queued, fut = queue.submit(
        run_kind="optimization",
        payload={"budget_bdt": 50000},
        worker_fn=lambda p, s: {"ok": True, "seed": s},
        seed=99,
    )
    assert queued.status == "queued"
    done = fut.result(timeout=5)
    assert done.status == "completed"
    assert done.result_json["seed"] == 99
