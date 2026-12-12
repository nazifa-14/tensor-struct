import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.thermal_rc import run_g1_benchmark_suite


def run_energyplus_reference_hook(idf_path: Path, epw_path: Path) -> dict[str, object]:
    """Check EnergyPlus CLI availability for offline reference runs without requiring install."""
    exe = shutil.which("energyplus")
    if exe is None:
        return {
            "available": False,
            "status": "energyplus_not_installed",
            "idf_path": str(idf_path),
            "epw_path": str(epw_path),
        }
    return {
        "available": True,
        "status": "ready",
        "executable": exe,
        "idf_path": str(idf_path),
        "epw_path": str(epw_path),
    }


def main() -> int:
    bench_path = ROOT / "data" / "benchmarks" / "bestest_suite.v1.json"
    reports = run_g1_benchmark_suite(bench_path)
    summary = [
        {
            "case_id": r.case_id,
            "is_held_out": r.is_held_out,
            "n_hours": r.n_hours,
            "cvrmse_pct": round(r.cvrmse_pct, 3),
            "nmbe_pct": round(r.nmbe_pct, 3),
            "peak_temp_error_k_delta": round(r.peak_temp_error_k_delta, 3),
            "cooling_kwh_error": round(r.cooling_kwh_error, 3) if r.cooling_kwh_error is not None else None,
            "gate_g1_passed": r.gate_g1_passed,
        }
        for r in reports
    ]
    print(json.dumps(summary, indent=2))
    return 0 if all(r.gate_g1_passed for r in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
