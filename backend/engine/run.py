"""One analysis run: validate input, simulate every package, Pareto, uncertainty, recommendation, hashed outputs."""
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from . import comfort, geometry, optimize, thermal, uncertainty, weather

SCHEMA_VERSION = "report/3"
VIZ_SCHEMA_VERSION = "viz/3"
FOCUS_DAYS = 14
STAGES = ("climate", "geometry", "thermal", "optimization", "uncertainty")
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
    "wall_insulation": "wall_render",
    "external_shading": "window_overhangs",
    "window_film": "glass_tint",
    "low_e_glazing": "glass_tint",
    "vegetation_shading": "trees",
    "night_ventilation": "vent_grilles",
    "cross_ventilation": "vent_grilles",
}
# which heat pathways each intervention acts on (used to explain recommendations)
ADDRESSES = {
    "cool_roof": ["roof"], "roof_insulation": ["roof"], "wall_insulation": ["walls"],
    "external_shading": ["windows"], "window_film": ["windows"], "low_e_glazing": ["windows"],
    "vegetation_shading": ["walls", "windows"], "night_ventilation": ["ventilation"], "cross_ventilation": ["ventilation"],
}
HIGHER_IS_BETTER = {"night_vent_ach", "ach_open"}

# field: (default, min, max). Strings and enums are checked separately in validate_input.
SPEC = {
    "width_m": (8.0, 3, 60), "depth_m": (10.0, 3, 60), "floors": (2, 1, 10), "floor_height_m": (3.0, 2.4, 5),
    "wwr_n": (0.2, 0, 0.8), "wwr_e": (0.15, 0, 0.8), "wwr_s": (0.2, 0, 0.8), "wwr_w": (0.15, 0, 0.8),
    "wall_u": (2.0, 0.2, 5), "roof_u": (2.5, 0.2, 5), "window_u": (5.7, 0.8, 6.5), "window_shgc": (0.7, 0.1, 0.9),
    "window_shading_factor": (1.0, 0.1, 1), "ew_shade_factor": (1.0, 0.3, 1),
    "wall_absorptance": (0.6, 0.1, 0.95), "roof_absorptance": (0.75, 0.1, 0.95),
    "thermal_mass_kj_m2k": (165.0, 50, 400), "ach_infiltration": (1.0, 0.1, 5), "ach_open": (6.0, 0, 30),
    "window_open_fraction": (0.6, 0, 1), "night_vent_ach": (0.0, 0, 20), "internal_gains_w_m2": (5.0, 0, 30),
    "cooling_setpoint_c": (26.0, 22, 30), "cooling_cop": (3.0, 1.5, 6),
    "start_doy": (91, 1, 365), "days": (61, 3, 92), "mc_samples": (32, 0, 64), "seed": (7, 0, 2**31 - 1),
}
INTEGER_FIELDS = {"floors", "start_doy", "days", "mc_samples", "seed"}
GEOMETRY_FIELDS = {"width_m", "depth_m", "floors", "floor_height_m", "wwr_n", "wwr_e", "wwr_s", "wwr_w"}
MODES = ("free_running", "conditioned")
PRIORITIES = ("balanced", "comfort", "cost")
# archetype -> internal gains default (W/m2): assumed typical occupancy and equipment, not measured
BUILDING_TYPES = {"house": 5.0, "apartment": 6.0, "classroom": 15.0, "office": 12.0}
# inputs whose values materially change results; quality is how many the user supplied instead of defaults
QUALITY_KEYS = ("wall_u", "roof_u", "window_u", "window_shgc", "roof_absorptance", "wall_absorptance",
                "thermal_mass_kj_m2k", "ach_infiltration", "window_open_fraction", "internal_gains_w_m2")

ASSUMPTIONS = [
    "Single thermal zone; the whole building is one lumped air-and-mass node (1R1C).",
    "Windows open only when outdoor air is cooler than indoor air (free-running mode only).",
    "Conditioned mode keeps windows closed and reports sensible cooling only.",
    "Internal gains are constant around the clock; the default depends on the building type.",
    "Clock time is treated as solar time for sun position.",
    "Intervention physical effects are assumed typical values from the catalog, not tested products.",
    "The likely cost is the midpoint of the placeholder range.",
]
LIMITATIONS = [
    "Climate is synthetic, not measured. Results show relative differences between packages, not real conditions.",
    "Not independently validated: gate G1 (EnergyPlus comparison) is not passed.",
    "Ground slab treated as adiabatic; roof sky long-wave radiation ignored.",
    "Latent load and dehumidification are not modelled; humidity is shown for context and caveats only.",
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
    unknown = set(raw) - set(SPEC) - {"name", "mode", "geometry", "geometry_confirmed_sha256", "building_type",
                                      "scenario", "priority", "budget_bdt"}
    if unknown:
        raise ValueError(f"unknown fields: {sorted(unknown)}")
    name = raw.get("name", "Untitled building")
    if not isinstance(name, str) or not 1 <= len(name) <= 80:
        raise ValueError("name must be a string of 1-80 characters")
    out = {"name": name}
    for key, options, default in (("mode", MODES, "free_running"), ("building_type", tuple(BUILDING_TYPES), "house"),
                                  ("scenario", weather.SCENARIOS, "typical_hot_season"), ("priority", PRIORITIES, "balanced")):
        v = raw.get(key, default)
        if v not in options:
            raise ValueError(f"{key} must be one of {options}")
        out[key] = v
    budget = raw.get("budget_bdt")
    if budget is not None and (isinstance(budget, bool) or not isinstance(budget, (int, float)) or not 0 < budget <= 1e8):
        raise ValueError("budget_bdt must be a positive number of BDT, or omitted")
    out["budget_bdt"] = float(budget) if budget is not None else None
    raw = dict(raw)
    provided = {k for k in QUALITY_KEYS if k in raw}
    if "internal_gains_w_m2" not in raw:
        raw["internal_gains_w_m2"] = BUILDING_TYPES[out["building_type"]]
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
    out["provided_inputs"] = sorted(provided)
    return out


def applicable_items(mode):
    return [it for it in CATALOG["items"] if mode in it["modes"]]


def apply_package(p, items):
    q = dict(p)
    for it in items:
        for k, v in it["effect"].items():
            q[k] = max(q[k], v) if k in HIGHER_IS_BETTER else min(q[k], v)  # never makes a building worse
    return q


def quantities(p):
    g = thermal.derive(p)
    return {"roof_area_m2": g["roof"], "window_area_m2": sum(g["win"].values()), "floor_area_m2": g["floor_area_total"],
            "wall_area_m2": sum(g["wall"].values()), "ew_facade_length_m": 2 * p["depth_m"]}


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


def input_quality(inp, sensitivity):
    provided = inp["provided_inputs"]
    n = len(provided)
    defaulted_sensitive = [r["input"] for r in sensitivity if r["input"] not in provided and r["swing"] > 0][:2]
    return {
        "level": "high" if n >= 7 else "medium" if n >= 3 else "low",
        "provided": provided,
        "defaulted": [k for k in QUALITY_KEYS if k not in provided],
        "geometry": "traced plan, confirmed" if "geometry" in inp else "rectangle dimensions",
        "measure_first": defaulted_sensitive,
        "note": "Share of influential inputs you supplied; defaults are assumed typical Dhaka construction, not measured.",
    }


def caveats(inp, items, climate):
    """Context rules: advice that depends on climate, building or practicality (proposal: no one-size-fits-all)."""
    out, ids = [], {it["id"] for it in items}
    for vid in ("night_ventilation", "cross_ventilation"):
        if vid in ids and climate["night_hours_rh_above_85_pct"] > 50:
            out.append({"intervention": vid, "rule": "humid_night_air",
                        "evidence": "climate.night_hours_rh_above_85_pct", "value": climate["night_hours_rh_above_85_pct"],
                        "text": f"Outdoor air is above 85% relative humidity in {climate['night_hours_rh_above_85_pct']}% of night hours. "
                                "Ventilation removes heat but brings moisture in; screens and a dehumidifying fan may be needed."})
        if vid in ids:
            out.append({"intervention": vid, "rule": "air_quality_security", "evidence": None, "value": None,
                        "text": "Check outdoor air quality, noise and security before relying on open windows."})
    if "cool_roof" in ids and inp["floors"] >= 3:
        out.append({"intervention": "cool_roof", "rule": "top_floor_benefit", "evidence": "input.floors", "value": inp["floors"],
                    "text": f"With {inp['floors']} floors, most of the roof benefit reaches the top floor; the single-zone result spreads it over the whole building."})
    if "vegetation_shading" in ids:
        out.append({"intervention": "vegetation_shading", "rule": "time_to_mature", "evidence": None, "value": None,
                    "text": "Trees take years to give full shade; the result assumes mature planting."})
    return out


def recommend(pkgs, base, budget, priority, obj, labels, top_groups):
    """Pick one package by the user's priority among feasible Pareto packages, with a traceable rationale."""
    index = {p["id"]: i for i, p in enumerate(pkgs)}
    feasible = [p for p in pkgs if p["pareto"] and p["id"] != base["id"] and p["objective"] < base["objective"]
                and (budget is None or p["cost_bdt"]["likely"] <= budget)]
    if not feasible:
        return {"package_id": None, "priority": priority, "budget_bdt": budget, "feasible_count": 0,
                "rationale": [{"text": "No Pareto package improves on the baseline within the budget.", "field_path": None}]}
    gain = lambda p: base["objective"] - p["objective"]  # noqa: E731
    if priority == "comfort":
        pick, why = min(feasible, key=lambda p: (p["objective"], p["cost_bdt"]["likely"])), "it gives the lowest result within the budget"
    elif priority == "cost":
        best = max(gain(p) for p in feasible)
        pick = min((p for p in feasible if gain(p) >= 0.5 * best), key=lambda p: p["cost_bdt"]["likely"])
        why = "it is the cheapest package that achieves at least half of the best available improvement"
    else:
        pick = max(feasible, key=lambda p: gain(p) / max(1.0, p["cost_bdt"]["likely"]))
        why = "it gives the largest reduction per likely BDT"
    i = index[pick["id"]]
    names = " + ".join(labels[x] for x in pick["interventions"])
    addressed = sorted({g for x in pick["interventions"] for g in ADDRESSES.get(x, [])} & set(top_groups))
    rationale = [
        {"text": f"Priority '{priority}': {pick['id']} ({names}) was chosen because {why}.", "field_path": f"packages[{i}].interventions"},
        {"text": f"{obj['label']}: {base['objective']} → {pick['objective']} {obj['unit']}.",
         "field_path": f"packages[{i}].objective"},
        {"text": f"Likely cost {pick['cost_bdt']['likely']:.0f} BDT (range {pick['cost_bdt']['low']:.0f}–{pick['cost_bdt']['high']:.0f}, placeholder).",
         "field_path": f"packages[{i}].cost_bdt"},
    ]
    if budget is not None:
        rationale.append({"text": f"Within the budget of {budget:.0f} BDT; {len(feasible)} Pareto packages qualified.",
                          "field_path": "recommendation.budget_bdt"})
    if addressed:
        rationale.append({"text": f"It acts on the largest heat sources in problem hours: {', '.join(addressed)}.",
                          "field_path": f"packages[{index[base['id']]}].heat_balance.kwh"})
    if pick["uncertainty"]:
        u = pick["uncertainty"]
        rationale.append({"text": f"Uncertainty range P10–P90: {u['p10']}–{u['p90']} {obj['unit']}.",
                          "field_path": f"packages[{i}].uncertainty"})
    return {"package_id": pick["id"], "priority": priority, "budget_bdt": budget, "feasible_count": len(feasible),
            "rationale": rationale}


def analyze(raw, created_at=None, progress=None):
    """Returns (report, viz). Deterministic: same input gives the same run_id and output_sha256.

    progress(stage, fraction) is called as work advances (used by background jobs).
    """
    started = time.perf_counter()
    step = progress or (lambda stage, fraction: None)
    inp = validate_input(raw)
    step("climate", 0.0)
    w = weather.generate(inp["start_doy"], inp["days"], inp["seed"], inp["scenario"])
    climate = weather.summary(w)
    warm = weather.slice_hours(w, 168)
    upper, clamped = comfort.upper_limit_80(w["t_out"])
    step("geometry", 0.1)
    obj = objective_def(inp["mode"])
    items = applicable_items(inp["mode"])
    labels = {it["id"]: it["label"] for it in items}
    qty = quantities(inp)

    def run(p):
        t0 = thermal.simulate(p, warm, w["t_out"][0])["t_end"]  # one-week warm-up
        sim = thermal.simulate(p, w, t0)
        return sim, metrics(p, sim, upper)

    pkgs, sims = [], {}
    combos = optimize.packages([it["id"] for it in items], {it["id"]: it["excludes"] for it in items})
    for i, ids in enumerate(combos):
        if i % 16 == 0:
            step("thermal", 0.15 + 0.5 * i / len(combos))
        chosen = [it for it in items if it["id"] in ids]
        p = apply_package(inp, chosen)
        sim, m = run(p)
        pid = f"P{i:03d}"
        sims[pid] = (sim, problem_hours(p, sim, upper))
        lo = sum(qty[it["quantity"]] * it["cost_bdt_per_unit"][0] for it in chosen)
        hi = sum(qty[it["quantity"]] * it["cost_bdt_per_unit"][1] for it in chosen)
        pkgs.append({"id": pid, "interventions": ids,
                     "cost_bdt": {"low": round(lo, -2), "likely": round((lo + hi) / 2, -2), "high": round(hi, -2)},
                     "metrics": m, "objective": m[obj["key"]], "pareto": False, "uncertainty": None, "heat_balance": None,
                     "within_budget": None if inp["budget_bdt"] is None else round((lo + hi) / 2, -2) <= inp["budget_bdt"]})

    step("optimization", 0.65)
    mask = optimize.pareto_mask([(p["cost_bdt"]["likely"], p["objective"]) for p in pkgs])
    for p, keep in zip(pkgs, mask):
        p["pareto"] = keep
    # detail (hourly series, heat balance) is stored for the baseline, single interventions and the Pareto front
    detail = {p["id"] for p in pkgs if p["pareto"] or len(p["interventions"]) <= 1}
    for p in pkgs:
        if p["id"] in detail:
            p["heat_balance"] = heat_balance(*sims[p["id"]])

    step("uncertainty", 0.75)
    samples = uncertainty.draw(inp["mc_samples"], inp["seed"])
    front = [p for p in pkgs if p["pareto"]]
    for k, p in enumerate(front):
        step("uncertainty", 0.75 + 0.2 * k / max(1, len(front)))
        if len(samples) >= 2:
            base_p = apply_package(inp, [it for it in items if it["id"] in p["interventions"]])
            p["uncertainty"] = uncertainty.percentiles([run(uncertainty.perturb(base_p, s))[1][obj["key"]] for s in samples])
    sensitivity = uncertainty.one_at_a_time(inp, lambda q: run(q)[1][obj["key"]])

    base = pkgs[0]
    top_groups = [g for g, v in sorted(base["heat_balance"]["kwh"].items(), key=lambda kv: -kv[1]) if v > 0][:3]
    recommendation = recommend(pkgs, base, inp["budget_bdt"], inp["priority"], obj, labels, top_groups)

    flags = ["SYNTHETIC_CLIMATE_NOT_MEASURED", "COSTS_ARE_PLACEHOLDERS", "G1_NOT_INDEPENDENTLY_VALIDATED"]
    if inp["scenario"] == "heatwave_stress_test":
        flags.append("HEATWAVE_STRESS_TEST_SCENARIO")
    if inp["mode"] == "conditioned":
        flags.append("SENSIBLE_ONLY_COOLING_NO_LATENT")
    elif clamped:
        flags.append("ASHRAE55_PREVAILING_MEAN_OUTSIDE_10_33_5C_CLAMPED")
    geo = geometry.analyse(inp["geometry"]) if "geometry" in inp else None
    if geo:
        flags.append("TRACED_PLAN_MODELLED_AS_EQUIVALENT_RECTANGLE")
    quality = input_quality(inp, sensitivity)
    if quality["level"] == "low":
        flags.append("LOW_INPUT_QUALITY_MOSTLY_DEFAULTS")

    input_sha = sha256({"input": inp, "engines": ENGINE_VERSIONS, "catalog": CATALOG["version"]})
    run_id = input_sha[:12]
    scenario_tag = f"synthetic_{inp['scenario']}"
    report = {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "name": inp["name"],
        "mode": inp["mode"],
        "building_type": inp["building_type"],
        "engine_versions": ENGINE_VERSIONS,
        "catalog_version": CATALOG["version"],
        "input": {k: v for k, v in inp.items() if k not in ("geometry", "provided_inputs")},
        "input_quality": quality,
        "geometry_summary": geo["summary"] if geo else None,
        "geometry_sha256": geo["geometry_sha256"] if geo else None,
        "input_sha256": input_sha,
        "scenario": {"tag": scenario_tag, "scenario_not_forecast": True, "climate": w["provenance"]},
        "climate": climate,
        "objective": obj,
        "baseline_id": base["id"],
        "packages": pkgs,
        "recommendation": recommendation,
        "caveats": caveats(inp, items, climate),
        "heat_balance_basis": ("Net heat flow into the zone during problem hours: hours above the comfort limit "
                               "(free-running) or hours with cooling (conditioned). Positive values add heat."),
        "detail_basis": "Hourly series and heat balance are stored for the baseline, single interventions and Pareto packages.",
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
    keep = [p["id"] for p in pkgs if p["id"] in detail]
    viz = {
        "schema_version": VIZ_SCHEMA_VERSION,
        "run_id": run_id,
        "input_sha256": input_sha,
        "engine_versions": ENGINE_VERSIONS,
        "scenario_tag": scenario_tag,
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
            "units": {"temperature": "degC", "ach": "1/h", "rh": "%", "wind_speed": "m/s", "wind_dir": "deg from north"},
            "step_hours": 1, "start_doy": inp["start_doy"], "start_hour": start, "hours": n,
            "hour": w["hour"][span],
            "t_out": [round(v, 1) for v in w["t_out"][span]],
            "rh": [round(v) for v in w["rh"][span]],
            "wind_speed": [round(v, 1) for v in w["wind_speed"][span]],
            "wind_dir": [round(v) for v in w["wind_dir"][span]],
            "comfort_upper": [round(v, 1) for v in upper[span]] if inp["mode"] == "free_running" else None,
            "zone_t": {pid: [round(v, 1) for v in sims[pid][0]["t_in"][span]] for pid in keep},
            "ach": {pid: [round(v, 1) for v in sims[pid][0]["ach"][span]] for pid in keep},
        },
        "daily": {
            "days": inp["days"],
            "t_out_max": daily(w["t_out"], max), "t_out_min": daily(w["t_out"], min),
            "comfort_upper": daily(upper, max) if inp["mode"] == "free_running" else None,
            "zone_t_max": {pid: daily(sims[pid][0]["t_in"], max) for pid in keep},
        },
        "sun": {"alt_deg": [round(v, 1) for v in w["sun_alt"][span]], "az_deg": [round(v, 1) for v in w["sun_az"][span]]},
        "interventions": {it["id"]: INTERVENTION_VISUALS[it["id"]] for it in items},
        "packages": {p["id"]: p["interventions"] for p in pkgs},
    }
    out_sha = sha256({"report": report, "viz": viz})
    report["output_sha256"] = viz["output_sha256"] = out_sha
    report["created_at"] = created_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    report["compute_seconds"] = round(time.perf_counter() - started, 2)  # not hashed: timing varies by machine
    step("done", 1.0)
    return report, viz


def summarize(report):
    """Row for the runs list (same shape in demo and live mode)."""
    pkgs = report["packages"]
    base = next(p for p in pkgs if p["id"] == report["baseline_id"])
    return {
        "run_id": report["run_id"], "name": report["name"], "mode": report["mode"],
        "building_type": report["building_type"],
        "scenario_tag": report["scenario"]["tag"], "objective": report["objective"],
        "baseline_objective": base["objective"],
        "best_pareto_objective": min(p["objective"] for p in pkgs if p["pareto"]),
        "recommended_id": report["recommendation"]["package_id"],
        "n_packages": len(pkgs), "n_pareto": sum(p["pareto"] for p in pkgs),
        "geometry_kind": "traced" if report.get("geometry_sha256") else "rectangle",
        "input_quality": report["input_quality"]["level"],
        "input_sha256": report["input_sha256"], "output_sha256": report["output_sha256"],
        "created_at": report["created_at"],
    }
