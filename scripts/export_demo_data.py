"""Export stored demo runs, viz files, gate snapshot, catalog and the sample plan for the static demo site.

Run after every change to engines, catalog or gates:  python scripts/export_demo_data.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.engine import assistant, gates, geometry, run, weather  # noqa: E402

OUT = ROOT / "frontend" / "public" / "demo-data"

# Sample plan: a five-storey walk-up apartment floor with a recessed balcony, traced in metres.
SAMPLE_PLAN = {
    "schema_version": geometry.SCHEMA,
    "units": "m",
    "north_deg": 10,
    "floors": 5,
    "floor_height_m": 3.0,
    "outline": [[0, 0], [14, 0], [14, 8], [11, 8], [11, 11], [0, 11]],
    "rooms": [
        {"name": "Living and dining", "polygon": [[0, 0], [7, 0], [7, 6], [0, 6]]},
        {"name": "Bedroom 1", "polygon": [[7, 0], [14, 0], [14, 5], [7, 5]]},
        {"name": "Bedroom 2", "polygon": [[7, 5], [11, 5], [11, 11], [7, 11]]},
        {"name": "Kitchen", "polygon": [[0, 6], [4, 6], [4, 11], [0, 11]]},
        {"name": "Bath", "polygon": [[4, 6], [7, 6], [7, 11], [4, 11]]},
    ],
    "windows": [
        {"edge": 0, "offset_m": 3.5, "width_m": 2.0, "height_m": 1.5},
        {"edge": 0, "offset_m": 10.5, "width_m": 2.0, "height_m": 1.5},
        {"edge": 1, "offset_m": 2.5, "width_m": 1.5, "height_m": 1.5},
        {"edge": 1, "offset_m": 6.5, "width_m": 1.2, "height_m": 1.2},
        {"edge": 2, "offset_m": 1.5, "width_m": 1.8, "height_m": 2.1, "sill_m": 0.3},
        {"edge": 4, "offset_m": 3.0, "width_m": 1.8, "height_m": 1.5},
        {"edge": 5, "offset_m": 3.0, "width_m": 1.2, "height_m": 1.2},
        {"edge": 5, "offset_m": 8.0, "width_m": 1.5, "height_m": 1.5},
    ],
    "doors": [{"edge": 4, "offset_m": 8.0, "width_m": 1.0}],
    "source": {"kind": "sample", "scale_px_per_m": 40},
}
SAMPLE_PX_PER_M, SAMPLE_ORIGIN_PX = 40, (80, 80)

DEMO_INPUTS = [
    {"name": "Two-storey concrete house, free-running", "mode": "free_running", "building_type": "house"},
    {"name": "Two-storey concrete house, air-conditioned", "mode": "conditioned", "building_type": "house", "budget_bdt": 200000},
    {"name": "Four-storey walk-up block, free-running", "mode": "free_running", "building_type": "apartment", "width_m": 12.0,
     "depth_m": 18.0, "floors": 4, "wwr_n": 0.25, "wwr_s": 0.25, "wwr_e": 0.1, "wwr_w": 0.1, "roof_u": 3.0, "priority": "comfort"},
]
SAMPLE_NAME = "Sample apartment, traced plan, free-running"
SAMPLE_CONTEXT = {"mode": "free_running", "building_type": "apartment", "scenario": "typical_hot_season",
                  "priority": "balanced", "budget_bdt": 150000}


def write(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")


def plan_svg(plan):
    """Procedural floor-plan drawing used as the sample underlay (no external images)."""
    k, (ox, oy) = SAMPLE_PX_PER_M, SAMPLE_ORIGIN_PX
    px = lambda p: (ox + p[0] * k, oy + p[1] * k)  # noqa: E731
    xs = [p[0] for p in plan["outline"]]
    ys = [p[1] for p in plan["outline"]]
    w, h = ox * 2 + max(xs) * k, oy * 2 + max(ys) * k + 40
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" viewBox="0 0 {w:.0f} {h:.0f}" '
           'font-family="monospace">', f'<rect width="{w:.0f}" height="{h:.0f}" fill="#fbfaf7"/>']
    for r in plan["rooms"]:
        pts = " ".join(f"{x:.0f},{y:.0f}" for x, y in map(px, r["polygon"]))
        out.append(f'<polygon points="{pts}" fill="none" stroke="#9a958c" stroke-width="2"/>')
        cx = sum(p[0] for p in r["polygon"]) / len(r["polygon"])
        cy = sum(p[1] for p in r["polygon"]) / len(r["polygon"])
        x, y = px((cx, cy))
        out.append(f'<text x="{x:.0f}" y="{y:.0f}" font-size="13" text-anchor="middle" fill="#55524c">{r["name"].upper()}</text>')
    pts = " ".join(f"{x:.0f},{y:.0f}" for x, y in map(px, plan["outline"]))
    out.append(f'<polygon points="{pts}" fill="none" stroke="#1b1f23" stroke-width="7" stroke-linejoin="miter"/>')
    n = len(plan["outline"])
    for kind, items in (("window", plan["windows"]), ("door", plan["doors"])):
        for o in items:
            a, b = plan["outline"][o["edge"]], plan["outline"][(o["edge"] + 1) % n]
            length = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
            ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
            s0 = (a[0] + ux * (o["offset_m"] - o["width_m"] / 2), a[1] + uy * (o["offset_m"] - o["width_m"] / 2))
            s1 = (a[0] + ux * (o["offset_m"] + o["width_m"] / 2), a[1] + uy * (o["offset_m"] + o["width_m"] / 2))
            (x0, y0), (x1, y1) = px(s0), px(s1)
            out.append(f'<line x1="{x0:.0f}" y1="{y0:.0f}" x2="{x1:.0f}" y2="{y1:.0f}" stroke="#fbfaf7" stroke-width="9"/>')
            colour = "#3a5a7a" if kind == "window" else "#a6461f"
            out.append(f'<line x1="{x0:.0f}" y1="{y0:.0f}" x2="{x1:.0f}" y2="{y1:.0f}" stroke="{colour}" stroke-width="3"/>')
    # scale bar (5 m) and north arrow
    sx, sy = ox, h - 40
    out.append(f'<line x1="{sx}" y1="{sy}" x2="{sx + 5 * k}" y2="{sy}" stroke="#1b1f23" stroke-width="2"/>')
    out.append(f'<text x="{sx}" y="{sy + 18}" font-size="12" fill="#1b1f23">0</text>')
    out.append(f'<text x="{sx + 5 * k}" y="{sy + 18}" font-size="12" fill="#1b1f23" text-anchor="middle">5 m</text>')
    nx, ny = w - 50, 50
    out.append(f'<g transform="rotate({plan["north_deg"]} {nx} {ny})"><path d="M{nx} {ny - 22} L{nx - 8} {ny + 10} '
               f'L{nx} {ny + 4} L{nx + 8} {ny + 10} Z" fill="#1b1f23"/><text x="{nx}" y="{ny - 28}" font-size="13" '
               f'text-anchor="middle" fill="#1b1f23">N</text></g>')
    out.append(f'<text x="{ox}" y="{oy - 30}" font-size="13" fill="#55524c">TYPICAL FLOOR PLAN · SAMPLE · NOT AN AS-BUILT DRAWING</text>')
    out.append("</svg>")
    return "\n".join(out)


def main():
    for sub in ("runs", "viz", "assistant"):
        for old in (OUT / sub).glob("*.json"):
            old.unlink()
    confirmed = geometry.analyse(SAMPLE_PLAN)
    sample_input = {"name": SAMPLE_NAME, **SAMPLE_CONTEXT, "geometry": SAMPLE_PLAN,
                    "geometry_confirmed_sha256": confirmed["geometry_sha256"]}
    heatwave = {**sample_input, "name": "Sample apartment, heatwave stress test", "scenario": "heatwave_stress_test"}
    rows, sample_run = [], None
    for inp in [sample_input, heatwave, *DEMO_INPUTS]:
        report, viz = run.analyze(inp)
        write(OUT / "runs" / f"{report['run_id']}.json", report)
        write(OUT / "viz" / f"{report['run_id']}.json", viz)
        write(OUT / "assistant" / f"{report['run_id']}.json", assistant.suggested_answers(report))
        rows.append(run.summarize(report))
        sample_run = sample_run or report["run_id"]
        print(f"{report['run_id']}  {report['name']}")
    write(OUT / "runs.json", rows)
    write(OUT / "catalog.json", run.CATALOG)
    (OUT / "sample-plan.svg").write_text(plan_svg(SAMPLE_PLAN), encoding="utf-8")
    write(OUT / "sample-plan.json", {
        "proposal": SAMPLE_PLAN, "geometry_sha256": confirmed["geometry_sha256"], "run_id": sample_run,
        "name": SAMPLE_NAME, "context": SAMPLE_CONTEXT, "building_types": run.BUILDING_TYPES, "image": "/demo-data/sample-plan.svg",
        "scale_px_per_m": SAMPLE_PX_PER_M, "origin_px": list(SAMPLE_ORIGIN_PX), "input_defaults": {
            k: v[0] for k, v in run.SPEC.items() if k not in run.GEOMETRY_FIELDS}})
    for scenario in weather.SCENARIOS:
        w = weather.generate(scenario=scenario)
        t, rh = w["t_out"], w["rh"]
        days = range(len(t) // 24)
        write(OUT / "climate" / f"{scenario}.json", {
            "summary": weather.summary(w), "provenance": w["provenance"],
            "daily": {"t_max": [round(max(t[d * 24:(d + 1) * 24]), 1) for d in days],
                      "t_min": [round(min(t[d * 24:(d + 1) * 24]), 1) for d in days],
                      "rh_max": [round(max(rh[d * 24:(d + 1) * 24])) for d in days],
                      "rh_min": [round(min(rh[d * 24:(d + 1) * 24])) for d in days]}})
    snap = gates.evaluate(source="demo_export")
    write(OUT / "gates.json", snap)
    print("gates:", ", ".join(f"{g['id']}={g['status']}" for g in snap["gates"]), "| commit", snap["snapshot"]["commit"])


if __name__ == "__main__":
    main()
