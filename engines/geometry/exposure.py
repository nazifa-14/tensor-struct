from dataclasses import dataclass
from typing import Literal

from engines.site import SiteObstruction, compute_shading_frac

from .contracts import ConfirmedBuildingGeometry
from .graph import _bbox_overlap_area_m2, _segment_overlap_m
from .validators import (
    polygon_area_m2,
    polygon_edge_lengths_m,
    polygon_edge_outward_azimuth_deg,
)

ExposureClass = Literal[
    "exposed_exterior",
    "shaded_exterior",
    "adiabatic_interior",
]


@dataclass(frozen=True)
class ClassifiedSurface:
    zone_id: str
    surface_type: Literal["wall", "roof", "opening"]
    surface_id: str
    area_m2: float
    azimuth_deg: float
    tilt_deg: float
    exposure_class: ExposureClass
    shaded_frac: float


def classify_building_exposures(
    building: ConfirmedBuildingGeometry,
    *,
    solar_elevation_deg: float = 45.0,
    solar_azimuth_deg: float = 180.0,
    obstructions: list[SiteObstruction] | None = None,
) -> tuple[ClassifiedSurface, ...]:
    """Classify wall, roof, and opening exposure using neighbor adjacency and site shading."""
    results: list[ClassifiedSurface] = []
    zones = building.zones

    for idx, zone in enumerate(zones):
        verts = zone.footprint.vertices
        edge_lengths = polygon_edge_lengths_m(zone.footprint)

        # 1. Walls & Openings
        for edge_idx, length_m in enumerate(edge_lengths):
            p1, p2 = verts[edge_idx], verts[edge_idx + 1]
            shared_len = 0.0
            for other_idx, other in enumerate(zones):
                if other_idx == idx or other.floor_level != zone.floor_level:
                    continue
                ov = other.footprint.vertices
                for oe in range(len(ov) - 1):
                    shared_len += _segment_overlap_m(p1, p2, ov[oe], ov[oe + 1])

            az_deg = polygon_edge_outward_azimuth_deg(zone.footprint, edge_idx)
            wall_area_m2 = length_m * zone.ceiling_height_m
            is_interior = shared_len >= length_m - 1e-6

            if is_interior:
                wall_class: ExposureClass = "adiabatic_interior"
                wall_shade = 1.0
            else:
                wall_shade = compute_shading_frac(
                    solar_elevation_deg=solar_elevation_deg,
                    solar_azimuth_deg=solar_azimuth_deg,
                    obstructions=obstructions,
                )
                wall_class = "shaded_exterior" if wall_shade >= 0.5 else "exposed_exterior"

            results.append(
                ClassifiedSurface(
                    zone_id=zone.zone_id,
                    surface_type="wall",
                    surface_id=f"{zone.zone_id}:wall:{edge_idx}",
                    area_m2=wall_area_m2,
                    azimuth_deg=az_deg,
                    tilt_deg=90.0,
                    exposure_class=wall_class,
                    shaded_frac=wall_shade,
                )
            )

            for op in zone.openings:
                if op.wall_edge_index != edge_idx:
                    continue
                if is_interior:
                    op_class: ExposureClass = "adiabatic_interior"
                    op_shade = 1.0
                else:
                    op_shade = compute_shading_frac(
                        solar_elevation_deg=solar_elevation_deg,
                        solar_azimuth_deg=solar_azimuth_deg,
                        obstructions=obstructions,
                        overhang_depth_m=op.overhang_depth_m,
                        window_height_m=op.height_m,
                    )
                    op_class = "shaded_exterior" if op_shade >= 0.5 else "exposed_exterior"
                results.append(
                    ClassifiedSurface(
                        zone_id=zone.zone_id,
                        surface_type="opening",
                        surface_id=op.id,
                        area_m2=op.width_m * op.height_m,
                        azimuth_deg=az_deg,
                        tilt_deg=90.0,
                        exposure_class=op_class,
                        shaded_frac=op_shade,
                    )
                )

        # 2. Roof
        roof_area_m2 = polygon_area_m2(zone.footprint)
        covered_above = any(
            other.floor_level == zone.floor_level + 1 and _bbox_overlap_area_m2(zone, other) > 1e-6
            for other in zones
        )
        if covered_above:
            roof_class: ExposureClass = "adiabatic_interior"
            roof_shade = 1.0
        else:
            roof_shade = compute_shading_frac(
                solar_elevation_deg=solar_elevation_deg,
                solar_azimuth_deg=solar_azimuth_deg,
                obstructions=obstructions,
            )
            roof_class = "shaded_exterior" if roof_shade >= 0.5 else "exposed_exterior"

        results.append(
            ClassifiedSurface(
                zone_id=zone.zone_id,
                surface_type="roof",
                surface_id=f"{zone.zone_id}:roof",
                area_m2=roof_area_m2,
                azimuth_deg=0.0,
                tilt_deg=0.0,
                exposure_class=roof_class,
                shaded_frac=roof_shade,
            )
        )

    return tuple(results)
