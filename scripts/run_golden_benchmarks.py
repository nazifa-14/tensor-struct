import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.thermal_rc import run_g1_benchmark_file


def main() -> int:
    bench_path = ROOT / "data" / "benchmarks" / "ashrae140_case600_dhaka.json"
    report = run_g1_benchmark_file(bench_path)
    summary = {
        "case_id": report.case_id,
        "n_hours": report.n_hours,
        "cvrmse_pct": round(report.cvrmse_pct, 3),
        "nmbe_pct": round(report.nmbe_pct, 3),
        "gate_g1_passed": report.gate_g1_passed,
    }
    print(json.dumps(summary, indent=2))
    return 0 if report.gate_g1_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
