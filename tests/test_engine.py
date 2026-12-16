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
    assert len(viz["series"]["t_out"]) == len(viz["sun"]["alt_deg"]) == hours
    pareto = {p["id"] for p in report["packages"] if p["pareto"]} | {"P00"}
    assert set(viz["series"]["t_in"]) == pareto == set(viz["packages"])
    assert all(len(v) == hours for v in viz["series"]["t_in"].values())


def test_conditioned_report():
    report, viz = run.analyze({**SMALL, "mode": "conditioned"})
    assert "SENSIBLE_ONLY_COOLING_NO_LATENT" in report["flags"]
    assert "night_ventilation" not in {it["id"] for it in report["catalog"]["items"]}
    assert report["objective"]["key"] == "cooling_kwh_elec"
    assert viz["series"]["comfort_upper"] is None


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
