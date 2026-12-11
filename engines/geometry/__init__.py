from .contracts import (
    ConfirmedBuildingGeometry,
    GeometryProposal,
    OpeningSpec,
    Point2D,
    Polygon2D,
    ZoneGeometrySpec,
)
from .exposure import ClassifiedSurface, ExposureClass, classify_building_exposures
from .graph import (
    BuildingGeometryMetrics,
    ThermalAdjacencyEdge,
    ZoneMetrics,
    build_thermal_adjacency_graph,
    compute_building_geometry_metrics,
    compute_zone_metrics,
)
from .validators import (
    confirm_building_geometry,
    polygon_area_m2,
    polygon_edge_lengths_m,
    polygon_edge_outward_azimuth_deg,
    validate_polygon_closed,
    validate_zone_geometry,
)

__all__ = [
    "BuildingGeometryMetrics",
    "ClassifiedSurface",
    "ConfirmedBuildingGeometry",
    "ExposureClass",
    "GeometryProposal",
    "OpeningSpec",
    "Point2D",
    "Polygon2D",
    "ThermalAdjacencyEdge",
    "ZoneGeometrySpec",
    "ZoneMetrics",
    "build_thermal_adjacency_graph",
    "classify_building_exposures",
    "compute_building_geometry_metrics",
    "compute_zone_metrics",
    "confirm_building_geometry",
    "polygon_area_m2",
    "polygon_edge_lengths_m",
    "polygon_edge_outward_azimuth_deg",
    "validate_polygon_closed",
    "validate_zone_geometry",
]
