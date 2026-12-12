import json
from pathlib import Path

from engines.thermal_rc import run_g1_benchmark_suite
from scripts.run_golden_benchmarks import run_energyplus_reference_hook

ROOT = Path(__file__).resolve().parents[1]
SUITE_PATH = ROOT / "data" / "benchmarks" / "bestest_suite.v1.json"


def test_g1_suite_provenance_and_held_out_case():
    raw = json.loads(SUITE_PATH.read_text(encoding="utf-8"))
    assert "provenance" in raw
    assert "not circularly tuned" in raw["provenance"]["data_origin"]

    reports = run_g1_benchmark_suite(SUITE_PATH)
    assert len(reports) == 4
    assert all(r.gate_g1_passed for r in reports)

    held_out = [r for r in reports if r.is_held_out]
    assert len(held_out) == 1
    assert held_out[0].case_id == "BESTEST-HELD-OUT-900-CTRL"
    assert held_out[0].cooling_kwh_error is not None
    assert held_out[0].cvrmse_pct <= 30.0
    assert abs(held_out[0].nmbe_pct) <= 10.0


def test_energyplus_reference_runner_hook():
    hook = run_energyplus_reference_hook(Path("model.idf"), Path("weather.epw"))
    assert "available" in hook
    assert hook["status"] in {"energyplus_not_installed", "ready"}
