"""Exhaustive package enumeration and Pareto filtering (cost vs objective, both minimised)."""
from itertools import combinations

VERSION = "optimizer-enumerate-0.2.0"


def packages(item_ids):
    """Every subset of interventions, smallest first. The empty set is the baseline."""
    return [list(c) for r in range(len(item_ids) + 1) for c in combinations(item_ids, r)]


def pareto_mask(points):
    """Brute force: a point is kept unless another point is <= on both axes and < on one."""
    return [
        not any(qx <= px and qy <= py and (qx < px or qy < py) for qx, qy in points)
        for px, py in points
    ]


def pareto_mask_sweep(points):
    """Independent sort-and-sweep implementation, used by gate G3 to cross-check pareto_mask."""
    mask = [False] * len(points)
    best_x, best_y = None, float("inf")
    for i in sorted(range(len(points)), key=lambda i: points[i]):
        x, y = points[i]
        if y < best_y or (y == best_y and x == best_x):
            mask[i] = True
            best_x, best_y = x, y
    return mask
