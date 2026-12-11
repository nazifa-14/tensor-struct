from dataclasses import dataclass
import math
from typing import Literal

from .contracts import ConfirmedBuildingGeometry, Point2D, ZoneGeometrySpec
from .validators import polygon_area_m2, polygon_edge_lengths_m, validate_zone_geometry


@dataclass(frozen=True)
class ZoneMetrics:
    zone_id: str
    floor_area_m2: float
    gross_wall_area_m2: float
    opening_area_m2: float
    net_opaque_wall_area_m2: float
    volume_m3: float
    wwr_frac: float
    wwr_pct: float


@dataclass(frozen=True)
class ThermalAdjacencyEdge:
    zone_a_id: str
    zone_b_id: str
    adjacency_type: Literal["shared_wall", "shared_floor_ceiling"]
    shared_area_m2: float


@dataclass(frozen=True)
class BuildingGeometryMetrics:
    building_id: str
    total_floor_area_m2: float
    total_volume_m3: float
    total_gross_wall_area_m2: float
    total_opening_area_m2: float
    overall_wwr_frac: float
    overall_wwr_pct: float
    zone_metrics: tuple[ZoneMetrics, ...]
    adjacency_edges: tuple[ThermalAdjacencyEdge, ...]
    neighbors: dict[str, tuple[str, ...]]


def compute_zone_metrics(zone: ZoneGeometrySpec) -> ZoneMetrics:
    validate_zone_geometry(zone)
    floor_area_m2 = polygon_area_m2(zone.footprint)
    perimeter_m = sum(polygon_edge_lengths_m(zone.footprint))
    gross_wall_area_m2 = perimeter_m * zone.ceiling_height_m
    opening_area_m2 = sum(op.width_m * op.height_m for op in zone.openings)
    net_opaque_wall_area_m2 = max(0.0, gross_wall_area_m2 - opening_area_m2)
    volume_m3 = floor_area_m2 * zone.ceiling_height_m
    wwr_frac = min(1.0, opening_area_m2 / gross_wall_area_m2) if gross_wall_area_m2 > 0 else 0.0
    return ZoneMetrics(
        zone_id=zone.zone_id,
        floor_area_m2=floor_area_m2,
        gross_wall_area_m2=gross_wall_area_m2,
        opening_area_m2=opening_area_m2,
        net_opaque_wall_area_m2=net_opaque_wall_area_m2,
        volume_m3=volume_m3,
        wwr_frac=wwr_frac,
        wwr_pct=wwr_frac * 100.0,
    )


def _segment_overlap_m(a1: Point2D, a2: Point2D, b1: Point2D, b2: Point2D, tol: float = 1e-6) -> float:
    """Return collinear overlap length in meters between two 2D segments."""
    dx_a, dy_a = a2.x_m - a1.x_m, a2.y_m - a1.y_m
    len_a = math.hypot(dx_a, dy_a)
    if len_a <= tol:
        return 0.0
    ux, uy = dx_a / len_a, dy_a / len_a

    # Check collinearity of b1 and b2 with line (a1, a2)
    cross1 = abs((b1.x_m - a1.x_m) * uy - (b1.y_m - a1.y_m) * ux)
    cross2 = abs((b2.x_m - a1.x_m) * uy - (b2.y_m - a1.y_m) * ux)
    if cross1 > tol or cross2 > tol:
        return 0.0

    proj_b1 = (b1.x_m - a1.x_m) * ux + (b1.y_m - a1.y_m) * uy
    proj_b2 = (b2.x_m - a1.x_m) * ux + (b2.y_m - a1.y_m) * uy
    lo = max(0.0, min(proj_b1, proj_b2))
    hi = min(len_a, max(proj_b1, proj_b2))
    return max(0.0, hi - lo)


def _bbox(zone: ZoneGeometrySpec) -> tuple[float, float, float, float]:
    xs = [p.x_m for p in zone.footprint.vertices]
    ys = [p.y_m for p in zone.footprint.vertices]
    return min(xs), min(ys), max(xs), max(ys)


def _bbox_overlap_area_m2(z1: ZoneGeometrySpec, z2: ZoneGeometrySpec) -> float:
    x1_min, y1_min, x1_max, y1_max = _bbox(z1)
    x2_min, y2_min, x2_max, y2_max = _bbox(z2)
    dx = max(0.0, min(x1_max, x2_max) - max(x1_min, x2_min))
    dy = max(0.0, min(y1_max, y2_max) - max(y1_min, y2_min))
    return dx * dy


def build_thermal_adjacency_graph(
    zones: tuple[ZoneGeometrySpec, ...],
) -> tuple[tuple[ThermalAdjacencyEdge, ...], dict[str, tuple[str, ...]]]:
    edges: list[ThermalAdjacencyEdge] = []
    neighbor_sets: dict[str, set[str]] = {z.zone_id: set() for z in zones}

    for i in range(len(zones)):
        for j in range(i + 1, len(zones)):
            za, zb = zones[i], zones[j]
            if za.floor_level == zb.floor_level:
                shared_len_m = 0.0
                va, vb = za.footprint.vertices, zb.footprint.vertices
                for ea in range(len(va) - 1):
                    for eb in range(len(vb) - 1):
                        shared_len_m += _segment_overlap_m(va[ea], va[ea + 1], vb[eb], vb[eb + 1])
                if shared_len_m > 1e-6:
                    shared_h = min(za.ceiling_height_m, zb.ceiling_height_m)
                    edges.append(
                        ThermalAdjacencyEdge(
                            zone_a_id=za.zone_id,
                            zone_b_id=zb.zone_id,
                            adjacency_type="shared_wall",
                            shared_area_m2=shared_len_m * shared_h,
                        )
                    )
                    neighbor_sets[za.zone_id].add(zb.zone_id)
                    neighbor_sets[zb.zone_id].add(za.zone_id)
            elif abs(za.floor_level - zb.floor_level) == 1:
                overlap_m2 = _bbox_overlap_area_m2(za, zb)
                if overlap_m2 > 1e-6:
                    edges.append(
                        ThermalAdjacencyEdge(
                            zone_a_id=za.zone_id,
                            zone_b_id=zb.zone_id,
                            adjacency_type="shared_floor_ceiling",
                            shared_area_m2=overlap_m2,
                        )
                    )
                    neighbor_sets[za.zone_id].add(zb.zone_id)
                    neighbor_sets[zb.zone_id].add(za.zone_id)

    neighbors = {zid: tuple(sorted(nset)) for zid, nset in neighbor_sets.items()}
    return tuple(edges), neighbors


def compute_building_geometry_metrics(building: ConfirmedBuildingGeometry) -> BuildingGeometryMetrics:
    z_metrics = tuple(compute_zone_metrics(z) for z in building.zones)
    edges, neighbors = build_thermal_adjacency_graph(building.zones)
    total_floor = sum(m.floor_area_m2 for m in z_metrics)
    total_vol = sum(m.volume_m3 for m in z_metrics)
    total_wall = sum(m.gross_wall_area_m2 for m in z_metrics)
    total_open = sum(m.opening_area_m2 for m in z_metrics)
    wwr_frac = min(1.0, total_open / total_wall) if total_wall > 0 else 0.0
    return BuildingGeometryMetrics(
        building_id=building.building_id,
        total_floor_area_m2=total_floor,
        total_volume_m3=total_vol,
        total_gross_wall_area_m2=total_wall,
        total_opening_area_m2=total_open,
        overall_wwr_frac=wwr_frac,
        overall_wwr_pct=wwr_frac * 100.0,
        zone_metrics=z_metrics,
        adjacency_edges=edges,
        neighbors=neighbors,
    )
