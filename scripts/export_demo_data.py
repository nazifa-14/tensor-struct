"""Export stored demo runs, viz files, gate snapshot and catalog for the static demo site.

Run after every change to engines, catalog or gates:  python scripts/export_demo_data.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.engine import gates, run  # noqa: E402

OUT = ROOT / "frontend" / "public" / "demo-data"

DEMO_INPUTS = [
    {"name": "Two-storey concrete house, free-running", "mode": "free_running"},
    {"name": "Two-storey concrete house, air-conditioned", "mode": "conditioned"},
    {"name": "Four-storey walk-up block, free-running", "mode": "free_running", "width_m": 12.0, "depth_m": 18.0,
     "floors": 4, "wwr_n": 0.25, "wwr_s": 0.25, "wwr_e": 0.1, "wwr_w": 0.1, "roof_u": 3.0,
     "internal_gains_w_m2": 7.0},
]


def write(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")


def main():
    for sub in ("runs", "viz"):
        for old in (OUT / sub).glob("*.json"):
            old.unlink()
    rows = []
    for inp in DEMO_INPUTS:
        report, viz = run.analyze(inp)
        write(OUT / "runs" / f"{report['run_id']}.json", report)
        write(OUT / "viz" / f"{report['run_id']}.json", viz)
        rows.append(run.summarize(report))
        print(f"{report['run_id']}  {report['name']}")
    write(OUT / "runs.json", rows)
    write(OUT / "catalog.json", run.CATALOG)
    snap = gates.evaluate(source="demo_export")
    write(OUT / "gates.json", snap)
    print("gates:", ", ".join(f"{g['id']}={g['status']}" for g in snap["gates"]), "| commit", snap["snapshot"]["commit"])


if __name__ == "__main__":
    main()
