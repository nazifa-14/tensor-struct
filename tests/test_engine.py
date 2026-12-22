import json

import pytest

from backend.engine import comfort, gates, optimize, run

SMALL = {"name": "test", "days": 4, "mc_samples": 3}


@pytest.mark.parametrize("bad", [
    {"bogus": 1},
    {"floors": 0},
    {"floors": 2.5},
    {"wall_u": True},
    {"wall_u": "2"},
    {"mode": "hybrid"},
    {"name": ""},
    {"days": 1000},
])
def test_validate_input_rejects(bad):
    with pytest.raises(ValueError):
        run.validate_input(bad)


def test_validate_input_defaults():
    p = run.validate_input({})
    assert p["mode"] == "free_running" and p["floors"] == 2 and isinstance(p["floors"], int)


def test_pareto_mask_toy():
    pts = [(0, 10), (5, 5), (6, 6), (10, 0), (5, 5)]
    assert optimize.pareto_mask(pts) == [True, True, False, True, True]
    assert optimize.pareto_mask_sweep(pts) == optimize.pareto_mask(pts)


def test_comfort_limit_and_clamp():
    upper, clamped = comfort.upper_limit_80([30.0] * 48)
    assert upper[0] == pytest.approx(0.31 * 30 + 21.3) and not clamped
    _, clamped = comfort.upper_limit_80([36.0] * 48)
    assert clamped


def test_free_running_report_has_no_cooling_energy():
    report, viz = run.analyze(SMALL)
    for p in report["packages"]:
        assert not any(k.startswith("cooling") for k in p["metrics"])
    assert report["scenario"]["scenario_not_forecast"] is True
    assert "night_ventilation" in {it["id"] for it in report["catalog"]["items"]}
    hours = SMALL["days"] * 24
    s = viz["series"]
    assert s["hours"] == hours == len(s["t_out"]) == len(viz["sun"]["alt_deg"])
    detail = {p["id"] for p in report["packages"] if p["pareto"] or len(p["interventions"]) <= 1}
    assert set(s["zone_t"]) == set(s["ach"]) == detail
    assert set(viz["packages"]) == {p["id"] for p in report["packages"]}
    assert all((p["heat_balance"] is None) == (p["id"] not in detail) for p in report["packages"])
    assert len(s["rh"]) == len(s["wind_speed"]) == hours
    assert all(len(v) == hours for v in s["zone_t"].values())
    assert len(viz["daily"]["t_out_max"]) == SMALL["days"]


def test_viz_contract_shape():
    _, viz = run.analyze(SMALL)
    assert viz["schema_version"] == "viz/3" and viz["scenario_not_forecast"] is True
    g = viz["geometry"]
    assert g["kind"] == "rectangle" and g["windows"] is None and len(g["footprint"]) == 4
    assert [f["facade"] for f in g["facades"]] == ["N", "E", "S", "W"]
    assert {f["exposure_class"] for f in g["facades"]} <= {"high", "medium", "low"}
    assert set(viz["interventions"].values()) <= set(run.INTERVENTION_VISUALS.values())
    assert viz["engine_versions"] == run.ENGINE_VERSIONS


def test_focus_window_is_hottest():
    t = [20.0] * 24 * 20 + [35.0] * 24 * 14 + [20.0] * 24 * 6
    assert run.focus_window(t, 40) == (24 * 20, 24 * 14)


def test_heat_balance_and_costs():
    report, _ = run.analyze(SMALL)
    for p in report["packages"]:
        c = p["cost_bdt"]
        assert c["low"] <= c["likely"] <= c["high"]
        hb = p["heat_balance"]
        if hb is None:
            continue
        assert set(hb["kwh"]) == {"roof", "walls", "windows", "ventilation", "internal"}
        assert sum(b["kwh"] for b in hb["by_surface"]) == pytest.approx(sum(hb["kwh"].values()), abs=0.5)
    rows = report["sensitivity"]["rows"]
    assert [r["swing"] for r in rows] == sorted((r["swing"] for r in rows), reverse=True)


def test_energy_balance_closes():
    from backend.engine import thermal, weather
    w = weather.generate(91, 5, 3)
    for mode in ("free_running", "conditioned"):
        p = run.validate_input({"mode": mode})
        sim = thermal.simulate(p, w, 29.0)
        gains = sum(sum(v) for v in sim["flows"].values()) * 3600
        stored = thermal.derive(p)["c"] * (sim["t_end"] - 29.0) + sum(sim["q_cool_w"]) * 3600
        assert gains == pytest.approx(stored, rel=1e-9)


def test_conditioned_report():
    report, viz = run.analyze({**SMALL, "mode": "conditioned"})
    assert "SENSIBLE_ONLY_COOLING_NO_LATENT" in report["flags"]
    assert "night_ventilation" not in {it["id"] for it in report["catalog"]["items"]}
    assert report["objective"]["key"] == "cooling_kwh_elec"
    assert viz["series"]["comfort_upper"] is None and viz["daily"]["comfort_upper"] is None


def test_packages_never_worse_than_baseline_inputs():
    report, _ = run.analyze(SMALL)
    base = next(p for p in report["packages"] if p["id"] == report["baseline_id"])
    full = max(report["packages"], key=lambda p: len(p["interventions"]))
    assert full["objective"] < base["objective"]


def test_hashes_are_deterministic_and_input_sensitive():
    a, va = run.analyze(SMALL, created_at="x")
    b, _ = run.analyze(SMALL, created_at="y")
    c, _ = run.analyze({**SMALL, "floors": 3}, created_at="x")
    assert a["output_sha256"] == b["output_sha256"] == va["output_sha256"]
    assert a["run_id"] == a["input_sha256"][:12] == va["run_id"]
    assert c["run_id"] != a["run_id"]


def test_gates_g2_g3_pass_and_g1_g4_pending():
    result = {g["id"]: g for g in gates.evaluate()["gates"]}
    assert result["G1"]["status"] == "pending"
    assert result["G2"]["status"] == "passed"
    assert result["G3"]["status"] == "passed"
    assert result["G4"]["status"] == "passed"
    assert "conditional on G1" in result["G2"]["qualifier"]


def test_g1_only_counts_genuine_energyplus(tmp_path, monkeypatch):
    monkeypatch.setattr(gates, "ENERGYPLUS_DIR", tmp_path)
    (tmp_path / "fake.json").write_text(json.dumps({"case": "600", "cvrmse_pct": 5, "nmbe_pct": 1, "held_out": True}))
    assert gates.g1()["status"] == "pending"
    (tmp_path / "c600.json").write_text(json.dumps(
        {"is_independent_energyplus": True, "case": "600", "cvrmse_pct": 12, "nmbe_pct": 3, "held_out": True}))
    assert gates.g1()["status"] == "passed"
    (tmp_path / "c900.json").write_text(json.dumps(
        {"is_independent_energyplus": True, "case": "900", "cvrmse_pct": 45, "nmbe_pct": 3}))
    assert gates.g1()["status"] == "partial"


def test_exclusions_skip_incompatible_packages():
    report, _ = run.analyze(SMALL)
    assert not any({"window_film", "low_e_glazing"} <= set(p["interventions"]) for p in report["packages"])
    assert len(report["packages"]) == 2 ** 9 - 2 ** 7  # 9 free-running items, minus combos holding both glazing options


@pytest.mark.parametrize("priority", ["balanced", "comfort", "cost"])
def test_recommendation_respects_budget_and_priority(priority):
    report, _ = run.analyze({**SMALL, "budget_bdt": 60000, "priority": priority})
    rec = report["recommendation"]
    pkg = next(p for p in report["packages"] if p["id"] == rec["package_id"])
    assert pkg["pareto"] and pkg["cost_bdt"]["likely"] <= 60000 and pkg["within_budget"]
    assert rec["rationale"] and all("text" in r for r in rec["rationale"])
    feasible = [p for p in report["packages"] if p["pareto"] and p["within_budget"] and p["objective"] < report["packages"][0]["objective"]]
    if priority == "comfort":
        assert pkg["objective"] == min(p["objective"] for p in feasible)


def test_building_type_scenario_quality_and_caveats():
    office, _ = run.analyze({**SMALL, "building_type": "office"})
    assert office["input"]["internal_gains_w_m2"] == 12.0
    hot, _ = run.analyze({**SMALL, "days": 30, "scenario": "heatwave_stress_test"})
    calm, _ = run.analyze({**SMALL, "days": 30})
    assert hot["climate"]["t_out_max_c"] > calm["climate"]["t_out_max_c"]
    assert "HEATWAVE_STRESS_TEST_SCENARIO" in hot["flags"]
    assert calm["input_quality"]["level"] == "low" and "LOW_INPUT_QUALITY_MOSTLY_DEFAULTS" in calm["flags"]
    rich, _ = run.analyze({**SMALL, "wall_u": 1.8, "roof_u": 2.2, "window_u": 5.5, "window_shgc": 0.6, "roof_absorptance": 0.7,
                           "wall_absorptance": 0.6, "thermal_mass_kj_m2k": 170})
    assert rich["input_quality"]["level"] == "high"
    assert {c["rule"] for c in calm["caveats"]} >= {"air_quality_security", "time_to_mature"}


def test_progress_callback_reports_stages():
    seen = []
    run.analyze(SMALL, progress=lambda stage, frac: seen.append(stage))
    assert seen[0] == "climate" and seen[-1] == "done" and {"thermal", "optimization", "uncertainty"} <= set(seen)
