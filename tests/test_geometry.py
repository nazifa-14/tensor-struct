import copy

import pytest

from backend.engine import geometry, run

# L-shaped plan, plan coordinates in metres (x right, y down), north = plan up.
L_PLAN = {
    "schema_version": "geometry-proposal/1",
    "units": "m",
    "north_deg": 0,
    "floors": 3,
    "floor_height_m": 3.0,
    "outline": [[0, 0], [12, 0], [12, 6], [6, 6], [6, 10], [0, 10]],
    "rooms": [{"name": "Living", "polygon": [[0, 0], [6, 0], [6, 6], [0, 6]]}],
    "windows": [
        {"edge": 0, "offset_m": 3, "width_m": 2, "height_m": 1.5},   # north
        {"edge": 0, "offset_m": 9, "width_m": 2, "height_m": 1.5},   # north
        {"edge": 4, "offset_m": 3, "width_m": 2.4, "height_m": 1.5},  # south (6,10)->(0,10)
        {"edge": 1, "offset_m": 3, "width_m": 1.2, "height_m": 1.2},  # east
    ],
    "doors": [{"edge": 4, "offset_m": 5, "width_m": 0.9}],
    "source": {"kind": "sample"},
}


def test_facades_and_wwr():
    g = geometry.analyse(L_PLAN)
    facades = [e["facade"] for e in g["world"]["edges"]]
    assert facades == ["N", "E", "S", "E", "S", "W"]
    s = g["summary"]
    assert s["facade_length_m"] == {"N": 12, "E": 10, "S": 12, "W": 10}
    assert s["footprint_area_m2"] == pytest.approx(96)
    assert s["wwr"]["N"] == pytest.approx(6 / 36, abs=1e-3)
    assert s["wwr"]["S"] == pytest.approx(3.6 / 36, abs=1e-3)
    assert s["wwr"]["W"] == 0
    assert g["engine_fields"]["width_m"] == 12 and g["engine_fields"]["depth_m"] == 10


def test_north_rotation_and_winding():
    rotated = copy.deepcopy(L_PLAN)
    rotated["north_deg"] = 90  # true north points to plan right
    assert [e["facade"] for e in geometry.analyse(rotated)["world"]["edges"]][:2] == ["W", "N"]
    reversed_plan = copy.deepcopy(L_PLAN)
    reversed_plan["outline"] = L_PLAN["outline"][::-1]
    reversed_plan["windows"] = []
    assert sorted(e["facade"] for e in geometry.analyse(reversed_plan)["world"]["edges"]) == sorted("NESESW")


@pytest.mark.parametrize("mutate, message", [
    (lambda p: p.update(outline=[[0, 0], [10, 10], [10, 0], [0, 10]]), "crosses"),
    (lambda p: p.update(outline=[[0, 0], [2, 0], [2, 2]]), "area"),
    (lambda p: p["windows"].append({"edge": 0, "offset_m": 3.5, "width_m": 1, "height_m": 1}), "overlaps"),
    (lambda p: p["windows"].append({"edge": 0, "offset_m": 11.9, "width_m": 1, "height_m": 1}), "fit"),
    (lambda p: p["windows"].append({"edge": 3, "offset_m": 2, "width_m": 2, "height_m": 2.9}), "taller"),
    (lambda p: p.update(floors=0), "floors"),
    (lambda p: p.update(extra=1), "unknown"),
])
def test_rejects_bad_proposals(mutate, message):
    p = copy.deepcopy(L_PLAN)
    mutate(p)
    with pytest.raises(ValueError, match=message):
        geometry.analyse(p)


def test_unconfirmed_geometry_never_runs():
    sha = geometry.analyse(L_PLAN)["geometry_sha256"]
    with pytest.raises(ValueError, match="not confirmed"):
        run.validate_input({"geometry": L_PLAN})
    with pytest.raises(ValueError, match="not confirmed"):
        run.validate_input({"geometry": L_PLAN, "geometry_confirmed_sha256": "0" * 64})
    with pytest.raises(ValueError, match="not both"):
        run.validate_input({"geometry": L_PLAN, "geometry_confirmed_sha256": sha, "width_m": 9})
    p = run.validate_input({"geometry": L_PLAN, "geometry_confirmed_sha256": sha})
    assert p["width_m"] == 12 and p["floors"] == 3


def test_traced_run_viz():
    sha = geometry.analyse(L_PLAN)["geometry_sha256"]
    report, viz = run.analyze({"name": "traced", "geometry": L_PLAN, "geometry_confirmed_sha256": sha, "days": 3, "mc_samples": 2})
    assert report["geometry_sha256"] == sha
    assert "TRACED_PLAN_MODELLED_AS_EQUIVALENT_RECTANGLE" in report["flags"]
    g = viz["geometry"]
    assert g["kind"] == "traced" and g["label"] == "Schematic massing from your inputs"
    assert len(g["footprint"]) == 6 and len(g["windows"]) == 4 and g["rooms"][0]["name"] == "Living"
