"""One analysis run: validate input, simulate every package, Pareto, uncertainty, hashed outputs."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from . import comfort, geometry, optimize, thermal, uncertainty, weather

SCHEMA_VERSION = "report/2"
VIZ_SCHEMA_VERSION = "viz/2"
SCENARIO_TAG = "synthetic_hot_season_demo"
FOCUS_DAYS = 14
CATALOG = json.loads((Path(__file__).parent / "catalog.json").read_text(encoding="utf-8"))
ENGINE_VERSIONS = {
    "weather": weather.VERSION,
    "geometry": geometry.VERSION,
    "thermal": thermal.VERSION,
    "comfort": comfort.VERSION,
    "optimizer": optimize.VERSION,
    "uncertainty": uncertainty.VERSION,
}
INTERVENTION_VISUALS = {
    "cool_roof": "roof_finish",
    "roof_insulation": "roof_insulation_layer",
    "external_shading": "window_overhangs",
    "low_e_glazing": "glass_tint",
    "night_ventilation": "vent_grilles",
}

# field: (default, min, max). Strings and enums are checked separately in validate_input.
SPEC = {
    "width_m": (8.0, 3, 60), "depth_m": (10.0, 3, 60), "floors": (2, 1, 10), "floor_height_m": (3.0, 2.4, 5),
    "wwr_n": (0.2, 0, 0.8), "wwr_e": (0.15, 0, 0.8), "wwr_s": (0.2, 0, 0.8), "wwr_w": (0.15, 0, 0.8),
    "wall_u": (2.0, 0.2, 5), "roof_u": (2.5, 0.2, 5), "window_u": (5.7, 0.8, 6.5), "window_shgc": (0.7, 0.1, 0.9),
    "window_shading_factor": (1.0, 0.1, 1), "wall_absorptance": (0.6, 0.1, 0.95), "roof_absorptance": (0.75, 0.1, 0.95),
    "thermal_mass_kj_m2k": (165.0, 50, 400), "ach_infiltration": (1.0, 0.1, 5), "ach_open": (6.0, 0, 30),
    "window_open_fraction": (0.6, 0, 1), "night_vent_ach": (0.0, 0, 20), "internal_gains_w_m2": (5.0, 0, 30),
    "cooling_setpoint_c": (26.0, 22, 30), "cooling_cop": (3.0, 1.5, 6),
    "start_doy": (91, 1, 365), "days": (61, 3, 92), "mc_samples": (32, 0, 64), "seed": (7, 0, 2**31 - 1),
}
INTEGER_FIELDS = {"floors", "start_doy", "days", "mc_samples", "seed"}
GEOMETRY_FIELDS = {"width_m", "depth_m", "floors", "floor_height_m", "wwr_n", "wwr_e", "wwr_s", "wwr_w"}
MODES = ("free_running", "conditioned")

ASSUMPTIONS = [
    "Single thermal zone; the whole building is one lumped air-and-mass node (1R1C).",
    "Windows open only when outdoor air is cooler than indoor air (free-running mode only).",
    "Conditioned mode keeps windows closed and reports sensible cooling only.",
    "Internal gains are constant around the clock.",
    "Clock time is treated as solar time for sun position.",
    "Intervention physical effects are assumed typical values from the catalog, not tested products.",
    "The likely cost is the midpoint of the placeholder range.",
]
LIMITATIONS = [
    "Climate is synthetic, not measured. Results show relative differences between packages, not real conditions.",
    "Not independently validated: gate G1 (EnergyPlus comparison) is not passed.",
    "Ground slab treated as adiabatic; roof sky long-wave radiation ignored.",
    "Latent load and dehumidification are not modelled.",
    "Costs are placeholder ranges, not quotes.",
    "Single zone: results cannot rank individual rooms; the heat balance ranks envelope surfaces instead.",
    "Decision support only. Not engineering certification or guaranteed savings.",
]


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha256(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()


def validate_input(raw):
    if not isinstance(raw, dict):
        raise ValueError("input must be a JSON object")
    unknown = set(raw) - set(SPEC) - {"name", "mode", "geometry", "geometry_confirmed_sha256"}
    if unknown:
        raise ValueError(f"unknown fields: {sorted(unknown)}")
    name = raw.get("name", "Untitled building")
    if not isinstance(name, str) or not 1 <= len(name) <= 80:
        raise ValueError("name must be a string of 1-80 characters")
    mode = raw.get("mode", "free_running")
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    raw = dict(raw)
    out = {"name": name, "mode": mode}
    if "geometry" in raw:
        # unconfirmed geometry never becomes a building: the caller must echo the hash from the confirm step
        g = geometry.analyse(raw["geometry"])
        if raw.get("geometry_confirmed_sha256") != g["geometry_sha256"]:
            raise ValueError("geometry is not confirmed: call the confirm-geometry step and pass its geometry_sha256")
        if GEOMETRY_FIELDS & set(raw):
            raise ValueError("pass either geometry or rectangle fields, not both")
        raw.update(g["engine_fields"])
        out["geometry"] = g["proposal"]
    elif "geometry_confirmed_sha256" in raw:
        raise ValueError("geometry_confirmed_sha256 given without geometry")
    for k, (default, lo, hi) in SPEC.items():
        v = raw.get(k, default)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError(f"{k} must be a number")
        if k in INTEGER_FIELDS and v != int(v):
            raise ValueError(f"{k} must be an integer")
        if not lo <= v <= hi:
            raise ValueError(f"{k}={v} outside allowed range [{lo}, {hi}]")
        out[k] = int(v) if k in INTEGER_FIELDS else float(v)
    return out


def applicable_items(mode):
    return [it for it in CATALOG["items"] if mode in it["modes"]]


def apply_package(p, items):
    q = dict(p)
    for it in items:
        for k, v in it["effect"].items():
            q[k] = max(q[k], v) if k == "night_vent_ach" else min(q[k], v)  # never makes a building worse
    return q


def quantities(p):
    g = thermal.derive(p)
    return {"roof_area_m2": g["roof"], "window_area_m2": sum(g["win"].values()), "floor_area_m2": g["floor_area_total"]}


def problem_hours(p, sim, upper):
    if p["mode"] == "conditioned":
        return [q > 0 for q in sim["q_cool_w"]]
    return [t > u for t, u in zip(sim["t_in"], upper)]


def metrics(p, sim, upper):
    if p["mode"] == "conditioned":
        kwh_th = sum(sim["q_cool_w"]) / 1000.0
        return {"cooling_kwh_thermal": round(kwh_th, 1), "cooling_kwh_elec": round(kwh_th / p["cooling_cop"], 1),
                "peak_cooling_kw": round(max(sim["q_cool_w"]) / 1000.0, 2), "hours_total": len(sim["t_in"])}
    excess = [t - u for t, u in zip(sim["t_in"], upper)]
    return {"overheating_degree_hours": round(sum(e for e in excess if e > 0), 1),
            "overheating_hours": sum(1 for e in excess if e > 0),
            "t_in_max_c": round(max(sim["t_in"]), 2), "t_in_mean_c": round(sum(sim["t_in"]) / len(sim["t_in"]), 2),
            "hours_total": len(sim["t_in"])}


def heat_balance(sim, mask):
    """Net heat into the zone per envelope component during problem hours (kWh)."""
    by = []
    for k in thermal.FLOW_KEYS:
        group, _, facade = k.partition("_")
        by.append({"id": k, "group": group, "facade": facade or None,
                   "kwh": round(sum(v for v, m in zip(sim["flows"][k], mask) if m) / 1000.0, 1)})
    groups = {}
    for b in by:
        groups[b["group"]] = round(groups.get(b["group"], 0.0) + b["kwh"], 1)
    return {"hours": sum(mask), "kwh": groups, "by_surface": sorted(by, key=lambda b: -b["kwh"])}


def objective_def(mode):
    if mode == "conditioned":
        return {"key": "cooling_kwh_elec", "label": "Cooling electricity (sensible only)", "unit": "kWh"}
    return {"key": "overheating_degree_hours", "label": "Overheating above ASHRAE 55 80% limit", "unit": "K·h"}


def focus_window(t_out, days):
    """Start hour of the hottest FOCUS_DAYS-day window (by outdoor mean), used for hourly viz series."""
    n = min(FOCUS_DAYS, days) * 24
    starts = range(0, len(t_out) - n + 1, 24)
    return max(starts, key=lambda s: sum(t_out[s:s + n])), n


def daily(series, fn):
    return [round(fn(series[i:i + 24]), 1) for i in range(0, len(series), 24)]


def exposure_class(value, top):
    return "high" if value >= 0.85 * top else "medium" if value >= 0.6 * top else "low"


def analyze(raw, created_at=None):
    """Returns (report, viz). Deterministic: same input gives the same run_id and output_sha256."""
    inp = validate_input(raw)
    w = weather.generate(inp["start_doy"], inp["days"], inp["seed"])
    warm = weather.slice_hours(w, 168)
    upper, clamped = comfort.upper_limit_80(w["t_out"])
    obj = objective_def(inp["mode"])
    items = applicable_items(inp["mode"])
    qty = quantities(inp)

    def run(p):
        t0 = thermal.simulate(p, warm, w["t_out"][0])["t_end"]  # one-week warm-up
        sim = thermal.simulate(p, w, t0)
        return sim, metrics(p, sim, upper)

    pkgs, sims = [], {}
    for i, ids in enumerate(optimize.packages([it["id"] for it in items])):
        chosen = [it for it in items if it["id"] in ids]
        p = apply_package(inp, chosen)
        sim, m = run(p)
        pid = f"P{i:02d}"
        sims[pid] = sim
        lo = sum(qty[it["quantity"]] * it["cost_bdt_per_unit"][0] for it in chosen)
        hi = sum(qty[it["quantity"]] * it["cost_bdt_per_unit"][1] for it in chosen)
        pkgs.append({"id": pid, "interventions": ids,
                     "cost_bdt": {"low": round(lo, -2), "likely": round((lo + hi) / 2, -2), "high": round(hi, -2)},
                     "metrics": m, "objective": m[obj["key"]], "pareto": False, "uncertainty": None,
                     "heat_balance": heat_balance(sim, problem_hours(p, sim, upper))})

    mask = optimize.pareto_mask([(p["cost_bdt"]["likely"], p["objective"]) for p in pkgs])
    samples = uncertainty.draw(inp["mc_samples"], inp["seed"])
    for p, keep in zip(pkgs, mask):
        p["pareto"] = keep
        if keep and len(samples) >= 2:
            base = apply_package(inp, [it for it in items if it["id"] in p["interventions"]])
            p["uncertainty"] = uncertainty.percentiles([run(uncertainty.perturb(base, s))[1][obj["key"]] for s in samples])
    sensitivity = uncertainty.one_at_a_time(inp, lambda q: run(q)[1][obj["key"]])

    flags = ["SYNTHETIC_CLIMATE_NOT_MEASURED", "COSTS_ARE_PLACEHOLDERS", "G1_NOT_INDEPENDENTLY_VALIDATED"]
    if inp["mode"] == "conditioned":
        flags.append("SENSIBLE_ONLY_COOLING_NO_LATENT")
    elif clamped:
        flags.append("ASHRAE55_PREVAILING_MEAN_OUTSIDE_10_33_5C_CLAMPED")
    geo = geometry.analyse(inp["geometry"]) if "geometry" in inp else None
    if geo:
        flags.append("TRACED_PLAN_MODELLED_AS_EQUIVALENT_RECTANGLE")

    input_sha = sha256({"input": inp, "engines": ENGINE_VERSIONS, "catalog": CATALOG["version"]})
    run_id = input_sha[:12]
    report = {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "name": inp["name"],
        "mode": inp["mode"],
        "engine_versions": ENGINE_VERSIONS,
        "catalog_version": CATALOG["version"],
        "input": {k: v for k, v in inp.items() if k != "geometry"},
        "geometry_summary": geo["summary"] if geo else None,
        "geometry_sha256": geo["geometry_sha256"] if geo else None,
        "input_sha256": input_sha,
        "scenario": {"tag": SCENARIO_TAG, "scenario_not_forecast": True, "climate": w["provenance"]},
        "objective": obj,
        "baseline_id": "P00",
        "packages": pkgs,
        "heat_balance_basis": ("Net heat flow into the zone during problem hours: hours above the comfort limit "
                               "(free-running) or hours with cooling (conditioned). Positive values add heat."),
        "uncertainty_method": {"method": "Monte Carlo, Pareto packages only", "samples": len(samples),
                               "inputs": uncertainty.describe()},
        "sensitivity": {"method": "One-at-a-time swing on the baseline (each input alone between its bounds; not Morris)",
                        "objective": obj["key"], "rows": sensitivity},
        "quantities": {k: round(v, 1) for k, v in qty.items()},
        "catalog": {"items": items, "provenance": CATALOG["provenance"], "price_basis": CATALOG["price_basis"]},
        "flags": flags,
        "assumptions": ASSUMPTIONS,
        "limitations": LIMITATIONS,
    }

    start, n = focus_window(w["t_out"], inp["days"])
    span = slice(start, start + n)
    world = geo["world"] if geo else geometry.rectangle_world(inp["width_m"], inp["depth_m"])
    irr = {f: sum(v) / 1000 for f, v in w["facade"].items()}
    top = max(irr.values())
    viz = {
        "schema_version": VIZ_SCHEMA_VERSION,
        "run_id": run_id,
        "input_sha256": input_sha,
        "engine_versions": ENGINE_VERSIONS,
        "scenario_tag": SCENARIO_TAG,
        "scenario_not_forecast": True,
        "geometry": {
            "kind": "traced" if geo else "rectangle",
            "label": "Schematic massing from your inputs" if geo else "Schematic massing from run inputs",
            "floors": inp["floors"], "floor_height_m": inp["floor_height_m"],
            "footprint": world["footprint"],
            "facades": [{**e, "irradiation_kwh_m2": round(irr[e["facade"]], 1),
                         "exposure_class": exposure_class(irr[e["facade"]], top)} for e in world["edges"]],
            "windows": world["windows"],
            "doors": world["doors"],
            "rooms": world["rooms"],
            "wwr": {f: inp[f"wwr_{f.lower()}"] for f in "NESW"},
            "engine_rectangle_m": [inp["width_m"], inp["depth_m"]],
        },
        "zones": [{"id": "zone-1", "label": "Whole building (single zone)", "floors": list(range(inp["floors"]))}],
        "series": {
            "units": {"temperature": "degC", "ach": "1/h"},
            "step_hours": 1, "start_doy": inp["start_doy"], "start_hour": start, "hours": n,
            "hour": w["hour"][span],
            "t_out": [round(v, 1) for v in w["t_out"][span]],
            "comfort_upper": [round(v, 1) for v in upper[span]] if inp["mode"] == "free_running" else None,
            "zone_t": {p["id"]: [round(v, 1) for v in sims[p["id"]]["t_in"][span]] for p in pkgs},
            "ach": {p["id"]: [round(v, 1) for v in sims[p["id"]]["ach"][span]] for p in pkgs},
        },
        "daily": {
            "days": inp["days"],
            "t_out_max": daily(w["t_out"], max), "t_out_min": daily(w["t_out"], min),
            "comfort_upper": daily(upper, max) if inp["mode"] == "free_running" else None,
            "zone_t_max": {p["id"]: daily(sims[p["id"]]["t_in"], max) for p in pkgs},
        },
        "sun": {"alt_deg": [round(v, 1) for v in w["sun_alt"][span]], "az_deg": [round(v, 1) for v in w["sun_az"][span]]},
        "interventions": {it["id"]: INTERVENTION_VISUALS[it["id"]] for it in items},
        "packages": {p["id"]: p["interventions"] for p in pkgs},
    }
    out_sha = sha256({"report": report, "viz": viz})
    report["output_sha256"] = viz["output_sha256"] = out_sha
    report["created_at"] = created_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    return report, viz


def summarize(report):
    """Row for the runs list (same shape in demo and live mode)."""
    pkgs = report["packages"]
    base = next(p for p in pkgs if p["id"] == report["baseline_id"])
    return {
        "run_id": report["run_id"], "name": report["name"], "mode": report["mode"],
        "scenario_tag": report["scenario"]["tag"], "objective": report["objective"],
        "baseline_objective": base["objective"],
        "best_pareto_objective": min(p["objective"] for p in pkgs if p["pareto"]),
        "n_packages": len(pkgs), "n_pareto": sum(p["pareto"] for p in pkgs),
        "geometry_kind": "traced" if report.get("geometry_sha256") else "rectangle",
        "input_sha256": report["input_sha256"], "output_sha256": report["output_sha256"],
        "created_at": report["created_at"],
    }
