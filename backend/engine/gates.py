"""G1-G4 gate evaluation. Every status is computed from evidence here; nothing is hard-coded as passed."""
import json
import math
import os
import random
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from . import optimize, run, thermal, weather

ROOT = Path(__file__).resolve().parents[2]
ENERGYPLUS_DIR = ROOT / "validation" / "energyplus"
# ASHRAE Guideline 14 hourly calibration criteria
CVRMSE_MAX_PCT, NMBE_MAX_PCT = 30.0, 10.0
CONDITIONAL_ON_G1 = "Passed on fixtures and analytic tests only. Physical accuracy is conditional on G1."


def _zero_weather(hours, t_out):
    return {"t_out": [t_out] * hours, "ghi": [0.0] * hours, "hour": [h % 24 for h in range(hours)],
            "facade": {f: [0.0] * hours for f in "NESW"}}


def _fixture(**over):
    p = run.validate_input({"name": "G2 fixture", "internal_gains_w_m2": 0, "window_open_fraction": 0})
    p.update(over)
    return p


def g1():
    refs = []
    for f in sorted(ENERGYPLUS_DIR.glob("*.json")) if ENERGYPLUS_DIR.exists() else []:
        d = json.loads(f.read_text(encoding="utf-8"))
        if d.get("is_independent_energyplus") is True:  # only genuine EnergyPlus-generated references count
            refs.append({"file": f.name, "case": d.get("case"), "cvrmse_pct": d.get("cvrmse_pct"),
                         "nmbe_pct": d.get("nmbe_pct"), "held_out": d.get("held_out", False)})
    if not refs:
        return {"status": "pending", "evidence": [{"check": "EnergyPlus reference results", "result": "none committed"}],
                "summary": "No independent EnergyPlus comparison yet. The model is not independently validated."}
    ok = [r for r in refs if r["cvrmse_pct"] is not None and r["nmbe_pct"] is not None
          and r["cvrmse_pct"] <= CVRMSE_MAX_PCT and abs(r["nmbe_pct"]) <= NMBE_MAX_PCT]
    passed = len(ok) == len(refs) and any(r["held_out"] for r in refs)
    return {"status": "passed" if passed else "partial", "evidence": refs,
            "summary": f"{len(ok)}/{len(refs)} EnergyPlus cases within Guideline 14 hourly limits"
                       f" (CVRMSE <= {CVRMSE_MAX_PCT}%, |NMBE| <= {NMBE_MAX_PCT}%); held-out case required."}


def g2():
    """Thermal engine against closed-form solutions."""
    checks = []
    # 1. steady state: T = To + Q/H
    p = _fixture(internal_gains_w_m2=10.0)
    g = thermal.derive(p)
    h = g["h_tr"] + run.thermal.RHO_CP_AIR * g["volume"] / 3600 * p["ach_infiltration"]
    expected = 30.0 + 10.0 * g["floor_area_total"] / h
    got = thermal.simulate(p, _zero_weather(24 * 30, 30.0), expected)["t_in"][-1]
    checks.append(("steady state T = To + Q/H", abs(got - expected), 1e-6))
    # 2. free decay: T(t) = To + (T0 - To) exp(-H t / C) after 24 h
    p = _fixture()
    g = thermal.derive(p)
    h = g["h_tr"] + run.thermal.RHO_CP_AIR * g["volume"] / 3600 * p["ach_infiltration"]
    got = thermal.simulate(p, _zero_weather(24, 0.0), 10.0)["t_end"]
    checks.append(("free decay after 24 h vs exponential", abs(got - 10.0 * math.exp(-h * 86400 / g["c"])), 0.05))
    # 3. conditioned steady state: Qc = H (To - Tsp) + Q
    p = _fixture(mode="conditioned", internal_gains_w_m2=8.0, cooling_setpoint_c=26.0)
    g = thermal.derive(p)
    h = g["h_tr"] + run.thermal.RHO_CP_AIR * g["volume"] / 3600 * p["ach_infiltration"]
    got = thermal.simulate(p, _zero_weather(48, 32.0), 26.0)["q_cool_w"][-1]
    expected = h * 6.0 + 8.0 * g["floor_area_total"]
    checks.append(("conditioned load Qc = H(To - Tsp) + Q, relative", abs(got - expected) / expected, 1e-6))
    # 4. energy balance closes: sum(flows) = C dT + cooling, on a realistic synthetic week, both modes
    w = weather.generate(91, 7, 7)
    for mode in ("free_running", "conditioned"):
        p = run.validate_input({"name": "G2 balance", "mode": mode})
        g = thermal.derive(p)
        sim = thermal.simulate(p, w, 30.0)
        gains = sum(sum(v) for v in sim["flows"].values()) * 3600
        stored = g["c"] * (sim["t_end"] - 30.0) + sum(sim["q_cool_w"]) * 3600
        scale = sum(abs(x) for v in sim["flows"].values() for x in v) * 3600
        checks.append((f"energy balance closure ({mode}), relative", abs(gains - stored) / scale, 1e-9))
    evidence = [{"check": c, "error": float(f"{e:.3g}"), "tolerance": t, "result": "pass" if e <= t else "fail"}
                for c, e, t in checks]
    passed = all(e["result"] == "pass" for e in evidence)
    return {"status": "passed" if passed else "failed", "evidence": evidence, "qualifier": CONDITIONAL_ON_G1,
            "summary": "Thermal engine matches closed-form solutions (verification, not validation)."}


def g3():
    """Optimizer: Pareto filter agrees with an independent implementation; runs are reproducible."""
    rng = random.Random(3)
    pts = [(rng.randint(0, 50), rng.randint(0, 50)) for _ in range(300)]  # integer grid forces ties
    pareto_ok = optimize.pareto_mask(pts) == optimize.pareto_mask_sweep(pts)
    small = {"name": "G3 fixture", "days": 3, "mc_samples": 2}
    a, _ = run.analyze(small, created_at="fixed")
    b, _ = run.analyze(small, created_at="fixed")
    repro_ok = a["output_sha256"] == b["output_sha256"]
    evidence = [
        {"check": "Pareto filter vs independent sweep on 300 points", "result": "pass" if pareto_ok else "fail"},
        {"check": "Same input gives identical output_sha256", "result": "pass" if repro_ok else "fail"},
        {"check": "Package enumeration is exhaustive (2^n subsets)",
         "result": "pass" if len(a["packages"]) == 2 ** len(run.applicable_items("free_running")) else "fail"},
    ]
    passed = all(e["result"] == "pass" for e in evidence)
    return {"status": "passed" if passed else "failed", "evidence": evidence, "qualifier": CONDITIONAL_ON_G1,
            "summary": "Optimizer is exhaustive, its Pareto filter is cross-checked, and runs are reproducible."}


def g4():
    return {"status": "pending", "evidence": [{"check": "Assistant claim grounding", "result": "not implemented"}],
            "summary": "No assistant yet. Claim-level grounding cannot be tested."}


GATES = [
    ("G1", "Independent validation (EnergyPlus / ASHRAE 140)", g1),
    ("G2", "Thermal engine verification (analytic)", g2),
    ("G3", "Optimizer correctness and reproducibility", g3),
    ("G4", "Assistant claim grounding", g4),
]


def commit_info():
    try:
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip())
    except (OSError, subprocess.CalledProcessError):
        return {"commit": os.environ.get("GIT_COMMIT", "uncommitted"), "dirty": None}
    return {"commit": sha, "dirty": dirty}


def evaluate(source="live"):
    gates = [{"id": gid, "name": name, **fn()} for gid, name, fn in GATES]
    return {"gates": gates, "engine_versions": run.ENGINE_VERSIONS, "catalog_version": run.CATALOG["version"],
            "snapshot": {**commit_info(), "source": source,
                         "evaluated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}}
