import math

import pytest

from backend.schemas.building import (
    GeometryProposalSchema,
    OpeningGeometrySchema,
    Point2DSchema,
    ZoneGeometrySchema,
)
from backend.schemas.common import Archetype
from backend.services.geometry_service import confirm_and_analyze_geometry
from engines.geometry import (
    GeometryProposal,
    OpeningSpec,
    Point2D,
    Polygon2D,
    ZoneGeometrySpec,
    classify_building_exposures,
    compute_building_geometry_metrics,
    compute_zone_metrics,
    confirm_building_geometry,
    polygon_area_m2,
    validate_polygon_closed,
    validate_zone_geometry,
)
from engines.site import SiteObstruction


def _rect(x0: float, y0: float, w: float, d: float) -> Polygon2D:
    return Polygon2D(
        (
            Point2D(x0, y0),
            Point2D(x0 + w, y0),
            Point2D(x0 + w, y0 + d),
            Point2D(x0, y0 + d),
            Point2D(x0, y0),
        )
    )


def test_closed_polygon_validation():
    unclosed = Polygon2D((Point2D(0, 0), Point2D(4, 0), Point2D(4, 3), Point2D(0, 3)))
    with pytest.raises(ValueError, match="not closed"):
        validate_polygon_closed(unclosed)

    zero_area = Polygon2D((Point2D(0, 0), Point2D(4, 0), Point2D(8, 0), Point2D(0, 0)))
    with pytest.raises(ValueError, match="positive non-zero area"):
        validate_polygon_closed(zero_area)

    assert math.isclose(polygon_area_m2(_rect(0, 0, 5.0, 4.0)), 20.0)


@pytest.mark.parametrize("w,d,h", [(4.0, 5.0, 3.0), (10.5, 6.2, 3.2), (8.0, 8.0, 4.0)])
def test_area_volume_and_wwr_consistency(w: float, d: float, h: float):
    opening = OpeningSpec(id="win-1", wall_edge_index=0, width_m=2.0, height_m=1.5)
    zone = ZoneGeometrySpec(
        zone_id="z1",
        name="Room",
        archetype="apartment",
        footprint=_rect(0, 0, w, d),
        floor_level=0,
        ceiling_height_m=h,
        openings=(opening,),
    )
    m = compute_zone_metrics(zone)
    assert math.isclose(m.floor_area_m2, w * d)
    assert math.isclose(m.volume_m3, m.floor_area_m2 * h)
    assert math.isclose(m.net_opaque_wall_area_m2 + m.opening_area_m2, m.gross_wall_area_m2)
    assert math.isclose(m.wwr_pct, m.wwr_frac * 100.0)
    assert 0.0 <= m.wwr_frac <= 1.0


def test_zone_opening_bounds_rejected():
    bad_opening = OpeningSpec(id="win-tall", wall_edge_index=0, width_m=2.0, height_m=2.5, sill_height_m=1.0)
    zone = ZoneGeometrySpec(
        zone_id="z1",
        name="Room",
        archetype="classroom",
        footprint=_rect(0, 0, 5.0, 4.0),
        floor_level=0,
        ceiling_height_m=3.0,
        openings=(bad_opening,),
    )
    with pytest.raises(ValueError, match="ceiling_height_m"):
        validate_zone_geometry(zone)


def test_confirmation_gate_and_adjacency_symmetry():
    z_ground_a = ZoneGeometrySpec("g_a", "Ground A", "apartment", _rect(0, 0, 5, 4), 0, 3.0)
    z_ground_b = ZoneGeometrySpec("g_b", "Ground B", "apartment", _rect(5, 0, 5, 4), 0, 3.0)
    z_upper_a = ZoneGeometrySpec("u_a", "Upper A", "apartment", _rect(0, 0, 5, 4), 1, 3.0)

    proposal = GeometryProposal(
        proposal_id="prop-1",
        name="Two-Story Walkup",
        archetype="apartment",
        zones=(z_ground_a, z_ground_b, z_upper_a),
        is_confirmed=False,
        confidence_score=0.8,
        assumptions=("Rectangular bay layout",),
        limitations=("Internal partitions simplified",),
    )

    with pytest.raises(ValueError, match="explicitly confirmed"):
        confirm_building_geometry(proposal, building_id="bldg-1")

    confirmed = confirm_building_geometry(proposal, building_id="bldg-1", confirm=True)
    assert confirmed.is_confirmed is True

    metrics = compute_building_geometry_metrics(confirmed)
    # Adjacency symmetry check
    for za, nbs in metrics.neighbors.items():
        for zb in nbs:
            assert za in metrics.neighbors[zb]

    assert "g_b" in metrics.neighbors["g_a"]
    assert "u_a" in metrics.neighbors["g_a"]
    assert "u_a" not in metrics.neighbors["g_b"]


def test_exposure_classification_and_backend_service():
    proposal_schema = GeometryProposalSchema(
        proposal_id="prop-2",
        name="Dhaka Classroom Block",
        archetype=Archetype.CLASSROOM,
        zones=[
            ZoneGeometrySchema(
                zone_id="c1",
                name="West Class",
                archetype=Archetype.CLASSROOM,
                vertices=[
                    Point2DSchema(x_m=0, y_m=0),
                    Point2DSchema(x_m=6, y_m=0),
                    Point2DSchema(x_m=6, y_m=5),
                    Point2DSchema(x_m=0, y_m=5),
                    Point2DSchema(x_m=0, y_m=0),
                ],
                floor_level=0,
                ceiling_height_m=3.2,
                openings=[
                    OpeningGeometrySchema(
                        id="w-south",
                        wall_edge_index=0,
                        width_m=2.0,
                        height_m=1.2,
                        overhang_depth_m=1.0,
                    )
                ],
            ),
            ZoneGeometrySchema(
                zone_id="c2",
                name="East Class",
                archetype=Archetype.CLASSROOM,
                vertices=[
                    Point2DSchema(x_m=6, y_m=0),
                    Point2DSchema(x_m=12, y_m=0),
                    Point2DSchema(x_m=12, y_m=5),
                    Point2DSchema(x_m=6, y_m=5),
                    Point2DSchema(x_m=6, y_m=0),
                ],
                floor_level=0,
                ceiling_height_m=3.2,
            ),
        ],
        is_confirmed=True,
        confidence_score=0.85,
        assumptions=["Shared party wall between c1 and c2"],
        limitations=["No parapet shading modeled"],
    )

    summary = confirm_and_analyze_geometry(
        proposal_schema,
        building_id="bldg-dhaka-1",
        solar_elevation_deg=50.0,
        solar_azimuth_deg=180.0,
        obstructions=[SiteObstruction(obstruction_height_m=0.0, distance_m=10.0, azimuth_deg=180.0)],
    )
    assert summary.is_confirmed is True
    assert math.isclose(summary.total_floor_area_m2, 60.0)
    by_id = {s.surface_id: s for s in summary.classified_surfaces}
    # Shared wall between c1 (edge 1: x=6, y=0->5) and c2 (edge 3: x=6, y=5->0) is adiabatic
    assert by_id["c1:wall:1"].exposure_class == "adiabatic_interior"
    assert by_id["c2:wall:3"].exposure_class == "adiabatic_interior"
    # Overhang-shaded window (1.0m * tan(50 deg) / 1.2m >= 0.5)
    assert by_id["w-south"].exposure_class == "shaded_exterior"
    assert by_id["c1:roof"].exposure_class == "exposed_exterior"
