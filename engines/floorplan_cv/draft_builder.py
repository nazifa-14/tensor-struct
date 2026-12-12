from dataclasses import dataclass

from engines.geometry import (
    GeometryProposal,
    OpeningSpec,
    Point2D,
    Polygon2D,
    ZoneGeometrySpec,
)

from .extractor import FloorplanExtractionResult


@dataclass(frozen=True)
class FloorplanHumanOverrides:
    confirmed: bool = False
    px_per_m_override: float | None = None
    ceiling_height_m_override: float | None = None
    room_label_overrides: dict[str, str] | None = None
    exclude_room_ids: tuple[str, ...] = ()


def build_geometry_proposal_from_floorplan(
    extraction: FloorplanExtractionResult,
    *,
    proposal_id: str,
    building_name: str,
    archetype: str,
    floor_level: int = 0,
    default_ceiling_height_m: float = 3.0,
    overrides: FloorplanHumanOverrides | None = None,
) -> GeometryProposal:
    """Convert CV extraction into an unconfirmed GeometryProposal unless explicitly confirmed."""
    ov = overrides or FloorplanHumanOverrides()
    px_per_m = ov.px_per_m_override if ov.px_per_m_override is not None else extraction.scale.px_per_m
    if px_per_m is None or px_per_m <= 0.0:
        raise ValueError("Valid scale px_per_m is required; provide human px_per_m_override")

    ceiling_h = ov.ceiling_height_m_override or default_ceiling_height_m
    if ceiling_h <= 0.0:
        raise ValueError("ceiling_height_m must be positive")

    excluded = set(ov.exclude_room_ids)
    label_map = ov.room_label_overrides or {}

    zones: list[ZoneGeometrySpec] = []
    for room in extraction.rooms:
        if room.room_id in excluded:
            continue
        x0 = room.x_px / px_per_m
        y0 = room.y_px / px_per_m
        w_m = room.width_px / px_per_m
        h_m = room.height_px / px_per_m

        footprint = Polygon2D(
            (
                Point2D(x0, y0),
                Point2D(x0 + w_m, y0),
                Point2D(x0 + w_m, y0 + h_m),
                Point2D(x0, y0 + h_m),
                Point2D(x0, y0),
            )
        )
        room_openings: list[OpeningSpec] = []
        for op in extraction.openings:
            if op.room_id != room.room_id:
                continue
            op_w_m = op.width_px / px_per_m
            op_h_m = op.height_m if op.height_m is not None else 1.2
            room_openings.append(
                OpeningSpec(
                    id=op.opening_id,
                    wall_edge_index=op.wall_edge_index,
                    width_m=op_w_m,
                    height_m=op_h_m,
                )
            )

        zones.append(
            ZoneGeometrySpec(
                zone_id=room.room_id,
                name=label_map.get(room.room_id, room.label),
                archetype=archetype,
                footprint=footprint,
                floor_level=floor_level,
                ceiling_height_m=ceiling_h,
                openings=tuple(room_openings),
            )
        )

    if not zones:
        raise ValueError("No zones remain after applying floor-plan exclusions")

    limitations = list(extraction.limitations)
    if extraction.ambiguity_flags:
        limitations.append("CV ambiguity flags: " + ", ".join(extraction.ambiguity_flags))

    return GeometryProposal(
        proposal_id=proposal_id,
        name=building_name,
        archetype=archetype,
        zones=tuple(zones),
        is_confirmed=ov.confirmed,
        confidence_score=extraction.overall_confidence_score,
        assumptions=extraction.assumptions,
        limitations=tuple(limitations),
    )
