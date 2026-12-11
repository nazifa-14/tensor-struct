import math

from .contracts import (
    ConfirmedBuildingGeometry,
    GeometryProposal,
    Point2D,
    Polygon2D,
    ZoneGeometrySpec,
)


def _signed_area_m2(vertices: tuple[Point2D, ...]) -> float:
    area2 = 0.0
    for i in range(len(vertices) - 1):
        p1, p2 = vertices[i], vertices[i + 1]
        area2 += p1.x_m * p2.y_m - p2.x_m * p1.y_m
    return 0.5 * area2


def polygon_area_m2(poly: Polygon2D) -> float:
    validate_polygon_closed(poly)
    return abs(_signed_area_m2(poly.vertices))


def polygon_edge_lengths_m(poly: Polygon2D) -> list[float]:
    validate_polygon_closed(poly)
    lengths: list[float] = []
    for i in range(len(poly.vertices) - 1):
        p1, p2 = poly.vertices[i], poly.vertices[i + 1]
        lengths.append(math.hypot(p2.x_m - p1.x_m, p2.y_m - p1.y_m))
    return lengths


def polygon_edge_outward_azimuth_deg(poly: Polygon2D, edge_index: int) -> float:
    """Return outward normal azimuth in degrees (0=N, 90=E, 180=S, 270=W)."""
    validate_polygon_closed(poly)
    n_edges = len(poly.vertices) - 1
    if not (0 <= edge_index < n_edges):
        raise ValueError(f"edge_index {edge_index} out of range [0, {n_edges})")

    signed = _signed_area_m2(poly.vertices)
    p1, p2 = poly.vertices[edge_index], poly.vertices[edge_index + 1]
    dx = p2.x_m - p1.x_m
    dy = p2.y_m - p1.y_m
    # CCW polygon -> outward normal is (dy, -dx); CW -> (-dy, dx)
    nx, ny = (dy, -dx) if signed > 0 else (-dy, dx)
    # Azimuth clockwise from North (+y)
    az = math.degrees(math.atan2(nx, ny)) % 360.0
    return az


def validate_polygon_closed(poly: Polygon2D) -> None:
    verts = poly.vertices
    if len(verts) < 4:
        raise ValueError("Closed polygon requires at least 4 vertices (first == last)")
    first, last = verts[0], verts[-1]
    if not (math.isclose(first.x_m, last.x_m, abs_tol=1e-9) and math.isclose(first.y_m, last.y_m, abs_tol=1e-9)):
        raise ValueError("Polygon is not closed: first and last vertices must match")
    if abs(_signed_area_m2(verts)) <= 1e-9:
        raise ValueError("Polygon must have positive non-zero area")


def validate_zone_geometry(zone: ZoneGeometrySpec) -> None:
    validate_polygon_closed(zone.footprint)
    if zone.ceiling_height_m <= 0.0:
        raise ValueError("ceiling_height_m must be positive")
    if zone.floor_level < 0:
        raise ValueError("floor_level must be non-negative")

    edge_lengths = polygon_edge_lengths_m(zone.footprint)
    for op in zone.openings:
        if not (0 <= op.wall_edge_index < len(edge_lengths)):
            raise ValueError(f"Opening {op.id} wall_edge_index out of range")
        if op.width_m <= 0.0 or op.height_m <= 0.0:
            raise ValueError(f"Opening {op.id} must have positive width_m and height_m")
        if op.sill_height_m < 0.0:
            raise ValueError(f"Opening {op.id} sill_height_m must be non-negative")
        if op.sill_height_m + op.height_m > zone.ceiling_height_m + 1e-9:
            raise ValueError(f"Opening {op.id} exceeds zone ceiling_height_m")
        if op.width_m > edge_lengths[op.wall_edge_index] + 1e-9:
            raise ValueError(f"Opening {op.id} width_m exceeds wall edge length")


def confirm_building_geometry(
    proposal: GeometryProposal,
    *,
    building_id: str,
    confirm: bool = False,
) -> ConfirmedBuildingGeometry:
    if not (proposal.is_confirmed or confirm):
        raise ValueError("Geometry proposal must be explicitly confirmed before promotion")
    if not proposal.zones:
        raise ValueError("Building geometry must contain at least one zone")
    if not (0.0 <= proposal.confidence_score <= 1.0):
        raise ValueError("confidence_score must be between 0.0 and 1.0")
    for z in proposal.zones:
        validate_zone_geometry(z)
    return ConfirmedBuildingGeometry(
        building_id=building_id,
        name=proposal.name,
        archetype=proposal.archetype,
        zones=proposal.zones,
        confidence_score=proposal.confidence_score,
        assumptions=proposal.assumptions,
        limitations=proposal.limitations,
    )
