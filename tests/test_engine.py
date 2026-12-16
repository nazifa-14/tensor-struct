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
    assert set(s["zone_t"]) == set(s["ach"]) == set(viz["packages"]) == {p["id"] for p in report["packages"]}
    assert all(len(v) == hours for v in s["zone_t"].values())
    assert len(viz["daily"]["t_out_max"]) == SMALL["days"]


def test_viz_contract_shape():
    _, viz = run.analyze(SMALL)
    assert viz["schema_version"] == "viz/2" and viz["scenario_not_forecast"] is True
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
    base = next(p for p in report["packages"] if p["id"] == "P00")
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
    assert result["G4"]["status"] == "pending"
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
