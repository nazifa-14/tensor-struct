from backend.schemas.building import BuildingGeometrySummarySchema, ClassifiedSurfaceSchema
from backend.schemas.common import UncertaintyMetadata
from backend.schemas.floorplan import (
    DetectedOpeningSchema,
    DetectedRoomSchema,
    FloorplanExtractionSchema,
    FloorplanHumanOverridesSchema,
)
from engines.floorplan_cv import (
    FloorplanExtractionResult,
    FloorplanHumanOverrides,
    build_geometry_proposal_from_floorplan,
    extract_floorplan_from_grid,
)
from engines.geometry import (
    classify_building_exposures,
    compute_building_geometry_metrics,
    confirm_building_geometry,
)


def extract_floorplan_draft(
    grid: list[list[str]],
    *,
    extraction_id: str = "fp-1",
    px_per_m: float | None = None,
    cell_px: float = 20.0,
    scale_confidence: float = 0.85,
    opening_hints: list[tuple[str, int, float]] | None = None,
) -> tuple[FloorplanExtractionResult, FloorplanExtractionSchema]:
    res = extract_floorplan_from_grid(
        grid,
        extraction_id=extraction_id,
        px_per_m=px_per_m,
        cell_px=cell_px,
        scale_confidence=scale_confidence,
        opening_hints=opening_hints,
    )
    schema = FloorplanExtractionSchema(
        extraction_id=res.extraction_id,
        px_per_m=res.scale.px_per_m,
        scale_valid=res.scale.is_valid,
        rooms=[
            DetectedRoomSchema(
                room_id=r.room_id,
                label=r.label,
                width_m=r.width_m,
                height_m=r.height_m,
                area_m2=r.area_m2,
                fill_ratio_frac=r.fill_ratio_frac,
                confidence_score=r.confidence_score,
                ambiguity_flags=list(r.ambiguity_flags),
            )
            for r in res.rooms
        ],
        openings=[
            DetectedOpeningSchema(
                opening_id=o.opening_id,
                room_id=o.room_id,
                wall_edge_index=o.wall_edge_index,
                width_m=o.width_m,
                height_m=o.height_m,
                confidence_score=o.confidence_score,
                ambiguity_flags=list(o.ambiguity_flags),
            )
            for o in res.openings
        ],
        overall_confidence_score=res.overall_confidence_score,
        ambiguity_flags=list(res.ambiguity_flags),
        requires_human_review=res.requires_human_review,
        uncertainty=UncertaintyMetadata(
            confidence_score=res.overall_confidence_score,
            assumptions=list(res.assumptions),
            data_source="occupancy_grid_geometry_parser",
        ),
        limitations=list(res.limitations),
    )
    return res, schema


def confirm_floorplan_to_building(
    extraction: FloorplanExtractionResult,
    *,
    proposal_id: str,
    building_id: str,
    building_name: str,
    overrides: FloorplanHumanOverridesSchema,
) -> BuildingGeometrySummarySchema:
    proposal = build_geometry_proposal_from_floorplan(
        extraction,
        proposal_id=proposal_id,
        building_name=building_name,
        archetype=overrides.archetype.value,
        overrides=FloorplanHumanOverrides(
            confirmed=overrides.confirmed,
            px_per_m_override=overrides.px_per_m_override,
            ceiling_height_m_override=overrides.ceiling_height_m_override,
            room_label_overrides=overrides.room_label_overrides,
            exclude_room_ids=tuple(overrides.exclude_room_ids),
        ),
    )
    confirmed = confirm_building_geometry(proposal, building_id=building_id)
    metrics = compute_building_geometry_metrics(confirmed)
    surfaces = classify_building_exposures(confirmed)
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
