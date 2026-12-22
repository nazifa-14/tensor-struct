"""Monte Carlo propagation of uncertain inputs. Ranges are assumptions, listed in every report."""
import random
from statistics import quantiles

VERSION = "uncertainty-mc-oat-0.2.0"

# name: (kind, low, high). "abs" replaces, "mul" scales, "add" shifts. Uniform distributions.
UNCERTAIN = {
    "window_open_fraction": ("abs", 0.2, 1.0),
    "ach_infiltration": ("mul", 0.5, 1.5),
    "internal_gains_w_m2": ("mul", 0.7, 1.3),
    "roof_absorptance": ("add", -0.1, 0.1),
}


def draw(n, seed):
    rng = random.Random(seed)
    return [{k: rng.uniform(lo, hi) for k, (_, lo, hi) in sorted(UNCERTAIN.items())} for _ in range(n)]


def perturb(p, sample):
    q = dict(p)
    for k, v in sample.items():
        kind = UNCERTAIN[k][0]
        q[k] = v if kind == "abs" else q[k] * v if kind == "mul" else q[k] + v
    q["roof_absorptance"] = min(0.95, max(0.05, q["roof_absorptance"]))
    return q


def percentiles(values):
    q = quantiles(values, n=10, method="inclusive")
    return {"p10": round(q[0], 1), "p50": round(q[4], 1), "p90": round(q[8], 1), "n": len(values)}


def describe():
    return [f"{k}: {kind} uniform [{lo}, {hi}]" for k, (kind, lo, hi) in sorted(UNCERTAIN.items())]


def one_at_a_time(p, objective):
    """Swing of the objective when each uncertain input moves alone between its bounds (not Morris)."""
    rows = []
    for k, (kind, lo, hi) in sorted(UNCERTAIN.items()):
        a, b = objective(perturb(p, {k: lo})), objective(perturb(p, {k: hi}))
        rows.append({"input": k, "kind": kind, "low": lo, "high": hi, "objective_low": round(a, 1),
                     "objective_high": round(b, 1), "swing": round(abs(b - a), 1)})
    return sorted(rows, key=lambda r: -r["swing"])
