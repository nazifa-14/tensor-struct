from backend.schemas.building import (
    BuildingGeometrySummarySchema,
    ClassifiedSurfaceSchema,
    GeometryProposalSchema,
)
from engines.geometry import (
    GeometryProposal,
    OpeningSpec,
    Point2D,
    Polygon2D,
    ZoneGeometrySpec,
    classify_building_exposures,
    compute_building_geometry_metrics,
    confirm_building_geometry,
)
from engines.site import SiteObstruction


def confirm_and_analyze_geometry(
    proposal: GeometryProposalSchema,
    *,
    building_id: str,
    confirm: bool = False,
    solar_elevation_deg: float = 45.0,
    solar_azimuth_deg: float = 180.0,
    obstructions: list[SiteObstruction] | None = None,
) -> BuildingGeometrySummarySchema:
    zones = tuple(
        ZoneGeometrySpec(
            zone_id=z.zone_id,
            name=z.name,
            archetype=z.archetype.value,
            footprint=Polygon2D(tuple(Point2D(v.x_m, v.y_m) for v in z.vertices)),
            floor_level=z.floor_level,
            ceiling_height_m=z.ceiling_height_m,
            openings=tuple(
                OpeningSpec(
                    id=op.id,
                    wall_edge_index=op.wall_edge_index,
                    width_m=op.width_m,
                    height_m=op.height_m,
                    sill_height_m=op.sill_height_m,
                    overhang_depth_m=op.overhang_depth_m,
                    u_value_w_m2k=op.u_value_w_m2k,
                )
                for op in z.openings
            ),
        )
        for z in proposal.zones
    )
    engine_proposal = GeometryProposal(
        proposal_id=proposal.proposal_id,
        name=proposal.name,
        archetype=proposal.archetype.value,
        zones=zones,
        is_confirmed=proposal.is_confirmed,
        confidence_score=proposal.confidence_score,
        assumptions=tuple(proposal.assumptions),
        limitations=tuple(proposal.limitations),
    )
    confirmed = confirm_building_geometry(engine_proposal, building_id=building_id, confirm=confirm)
    metrics = compute_building_geometry_metrics(confirmed)
    surfaces = classify_building_exposures(
        confirmed,
        solar_elevation_deg=solar_elevation_deg,
        solar_azimuth_deg=solar_azimuth_deg,
        obstructions=obstructions,
    )
    return BuildingGeometrySummarySchema(
        building_id=confirmed.building_id,
        total_floor_area_m2=metrics.total_floor_area_m2,
        total_volume_m3=metrics.total_volume_m3,
        total_gross_wall_area_m2=metrics.total_gross_wall_area_m2,
        total_opening_area_m2=metrics.total_opening_area_m2,
        overall_wwr_frac=metrics.overall_wwr_frac,
        overall_wwr_pct=metrics.overall_wwr_pct,
        neighbors={k: list(v) for k, v in metrics.neighbors.items()},
        classified_surfaces=[
            ClassifiedSurfaceSchema(
                zone_id=s.zone_id,
                surface_type=s.surface_type,
                surface_id=s.surface_id,
                area_m2=s.area_m2,
                azimuth_deg=s.azimuth_deg,
                tilt_deg=s.tilt_deg,
                exposure_class=s.exposure_class,
                shaded_frac=s.shaded_frac,
            )
            for s in surfaces
        ],
        confidence_score=confirmed.confidence_score,
        assumptions=list(confirmed.assumptions),
        limitations=list(confirmed.limitations),
    )
