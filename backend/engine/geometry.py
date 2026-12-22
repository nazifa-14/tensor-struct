"""Traced plan geometry: validate a GeometryProposal and derive engine inputs.

The thermal engine models an equivalent rectangle with the same facade lengths per orientation.
The proposal itself is kept for the 3D view, labelled "schematic massing from your inputs".
Coordinates: plan metres with x to the right and y down; world metres with x east and z south.
"""
import hashlib
import json
import math

VERSION = "geometry-0.1.0"
SCHEMA = "geometry-proposal/1"
MAX_WWR = 0.8
DEFAULT_SILL_M = 0.9


def _num(v, name, lo, hi):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"{name} must be a number")
    if not lo <= v <= hi:
        raise ValueError(f"{name}={v} outside allowed range [{lo}, {hi}]")
    return float(v)


def _points(pts, name, lo=3, hi=64):
    if not isinstance(pts, list) or not lo <= len(pts) <= hi:
        raise ValueError(f"{name} needs {lo}-{hi} points")
    out = []
    for p in pts:
        if not isinstance(p, list) or len(p) != 2:
            raise ValueError(f"{name} points must be [x, y] pairs")
        out.append([_num(p[0], f"{name} x", -500, 500), _num(p[1], f"{name} y", -500, 500)])
    return out


def signed_area(pts):
    return 0.5 * sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _intersects(p1, p2, q1, q2):
    d1, d2, d3, d4 = _cross(q1, q2, p1), _cross(q1, q2, p2), _cross(p1, p2, q1), _cross(p1, p2, q2)
    return (d1 * d2 < 0) and (d3 * d4 < 0)


def is_simple(pts):
    n = len(pts)
    for i in range(n):
        for j in range(i + 1, n):
            if abs(i - j) in (1, n - 1):
                continue  # adjacent edges share a vertex
            if _intersects(pts[i], pts[(i + 1) % n], pts[j], pts[(j + 1) % n]):
                return False
    return True


def to_world(pts, north_deg):
    """Rotate plan points so true north points to world -z."""
    t = math.radians(north_deg)
    c, s = math.cos(t), math.sin(t)
    return [[x * c + y * s, -x * s + y * c] for x, y in pts]


def facade_of_normal(nx, nz):
    az = math.degrees(math.atan2(nx, -nz)) % 360  # clockwise from north
    return "NESW"[int(((az + 45) % 360) // 90)]


def edges(world):
    """Each edge with length, outward normal and the facade it faces."""
    sign = 1 if signed_area(world) > 0 else -1
    out = []
    for i, p0 in enumerate(world):
        p1 = world[(i + 1) % len(world)]
        dx, dz = p1[0] - p0[0], p1[1] - p0[1]
        length = math.hypot(dx, dz)
        nx, nz = (dz / length, -dx / length) if sign > 0 else (-dz / length, dx / length)
        out.append({"edge": i, "length_m": length, "normal": [nx, nz], "facade": facade_of_normal(nx, nz)})
    return out


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _openings(items, kind, edge_list, fh, with_height):
    if not isinstance(items, list) or len(items) > 400:
        raise ValueError(f"{kind} must be a list of at most 400 items")
    out, spans = [], {}
    for k, o in enumerate(items):
        if not isinstance(o, dict):
            raise ValueError(f"{kind}[{k}] must be an object")
        e = o.get("edge")
        if not isinstance(e, int) or isinstance(e, bool) or not 0 <= e < len(edge_list):
            raise ValueError(f"{kind}[{k}].edge must be an edge index")
        length = edge_list[e]["length_m"]
        w = _num(o.get("width_m"), f"{kind}[{k}].width_m", 0.3, 20)
        c = _num(o.get("offset_m"), f"{kind}[{k}].offset_m", 0, 1000)
        if c - w / 2 < 0.1 or c + w / 2 > length - 0.1:
            raise ValueError(f"{kind}[{k}] does not fit on edge {e} ({length:.2f} m)")
        item = {"edge": e, "offset_m": round(c, 3), "width_m": round(w, 3)}
        if with_height:
            h = _num(o.get("height_m"), f"{kind}[{k}].height_m", 0.3, fh - 0.1)
            sill = _num(o.get("sill_m", DEFAULT_SILL_M), f"{kind}[{k}].sill_m", 0, fh - 0.3)
            if sill + h > fh - 0.05:
                raise ValueError(f"{kind}[{k}] is taller than the floor")
            item.update({"height_m": round(h, 3), "sill_m": round(sill, 3)})
        for a, b in spans.get(e, []):
            if c - w / 2 < b and a < c + w / 2:
                raise ValueError(f"{kind}[{k}] overlaps another opening on edge {e}")
        spans.setdefault(e, []).append((c - w / 2, c + w / 2))
        out.append(item)
    return out


def analyse(proposal):
    """Validate a proposal. Returns the normalised proposal, engine fields, world geometry and its hash."""
    if not isinstance(proposal, dict) or proposal.get("schema_version") != SCHEMA:
        raise ValueError(f"geometry must be a {SCHEMA} object")
    unknown = set(proposal) - {"schema_version", "units", "north_deg", "floors", "floor_height_m", "outline",
                               "rooms", "windows", "doors", "source"}
    if unknown:
        raise ValueError(f"unknown geometry fields: {sorted(unknown)}")
    if proposal.get("units", "m") != "m":
        raise ValueError("geometry units must be metres")
    floors = proposal.get("floors")
    if not isinstance(floors, int) or isinstance(floors, bool) or not 1 <= floors <= 10:
        raise ValueError("floors must be an integer 1-10")
    fh = _num(proposal.get("floor_height_m"), "floor_height_m", 2.4, 5)
    north = _num(proposal.get("north_deg", 0), "north_deg", 0, 360)
    outline = _points(proposal.get("outline"), "outline")
    if not is_simple(outline):
        raise ValueError("outline crosses itself")
    area = abs(signed_area(outline))
    if not 10 <= area <= 5000:
        raise ValueError(f"footprint area {area:.1f} m2 outside 10-5000 m2")

    world = to_world(outline, north)
    edge_list = edges(world)
    windows = _openings(proposal.get("windows", []), "windows", edge_list, fh, True)
    doors = _openings(proposal.get("doors", []), "doors", edge_list, fh, False)
    rooms = []
    for k, r in enumerate(proposal.get("rooms", [])[:60]):
        name = r.get("name") if isinstance(r, dict) else None
        if not isinstance(name, str) or not 1 <= len(name) <= 40:
            raise ValueError(f"rooms[{k}].name must be 1-40 characters")
        rooms.append({"name": name, "polygon": _points(r.get("polygon"), f"rooms[{k}].polygon")})

    facade_len = {f: sum(e["length_m"] for e in edge_list if e["facade"] == f) for f in "NESW"}
    glazed = {f: 0.0 for f in "NESW"}
    for w in windows:
        glazed[edge_list[w["edge"]]["facade"]] += w["width_m"] * w["height_m"]
    wwr = {f: (glazed[f] / (facade_len[f] * fh) if facade_len[f] else 0.0) for f in "NESW"}
    for f, v in wwr.items():
        if v > MAX_WWR:
            raise ValueError(f"window-to-wall ratio on the {f} facade is {v:.2f}; the engine allows up to {MAX_WWR}")
    width, depth = (facade_len["N"] + facade_len["S"]) / 2, (facade_len["E"] + facade_len["W"]) / 2
    if width < 3 or depth < 3:
        raise ValueError("outline needs walls facing all four orientations (equivalent rectangle below 3 m)")

    normalised = {"schema_version": SCHEMA, "units": "m", "north_deg": north, "floors": floors, "floor_height_m": fh,
                  "outline": outline, "rooms": rooms, "windows": windows, "doors": doors,
                  "source": proposal.get("source") if isinstance(proposal.get("source"), dict) else {}}
    normalised["source"] = {k: v for k, v in normalised["source"].items() if k in ("kind", "scale_px_per_m", "file_sha256")}
    return {
        "proposal": normalised,
        "geometry_sha256": hashlib.sha256(canonical(normalised).encode()).hexdigest(),
        "engine_fields": {"width_m": round(width, 3), "depth_m": round(depth, 3), "floors": floors, "floor_height_m": fh,
                          **{f"wwr_{f.lower()}": round(v, 4) for f, v in wwr.items()}},
        "summary": {"footprint_area_m2": round(area, 2), "equivalent_rectangle_m": [round(width, 2), round(depth, 2)],
                    "equivalent_area_ratio": round(width * depth / area, 3),
                    "facade_length_m": {f: round(v, 2) for f, v in facade_len.items()},
                    "wwr": {f: round(v, 3) for f, v in wwr.items()}, "n_windows": len(windows), "n_rooms": len(rooms)},
        "world": {"footprint": [[round(x, 3), round(z, 3)] for x, z in world],
                  "edges": [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in e.items() if k != "normal"} for e in edge_list],
                  "windows": windows, "doors": doors,
                  "rooms": [{"name": r["name"], "polygon": [[round(x, 3), round(z, 3)] for x, z in to_world(r["polygon"], north)]} for r in rooms]},
    }


def rectangle_world(width, depth):
    """World footprint of the engine's rectangle, edges in N, E, S, W order."""
    w, d = width / 2, depth / 2
    footprint = [[-w, -d], [w, -d], [w, d], [-w, d]]
    return {"footprint": footprint,
            "edges": [{"edge": e["edge"], "length_m": round(e["length_m"], 3), "facade": e["facade"]} for e in edges(footprint)],
            "windows": None, "doors": [], "rooms": []}
