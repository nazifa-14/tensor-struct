import math

import pytest

from backend.schemas.common import Archetype
from backend.schemas.floorplan import FloorplanHumanOverridesSchema
from backend.services.floorplan_service import (
    confirm_floorplan_to_building,
    extract_floorplan_draft,
)
from engines.floorplan_cv import (
    FloorplanHumanOverrides,
    build_geometry_proposal_from_floorplan,
    extract_floorplan_from_grid,
)
from engines.geometry import confirm_building_geometry


def _sample_grid() -> list[list[str]]:
    # 4x6 grid, cell_px=20 -> 120px x 80px. At px_per_m=20 -> 1 cell = 1m x 1m.
    return [
        ["R1", "R1", "R1", "R2", "R2", "R2"],
        ["R1", "R1", "R1", "R2", "R2", "R2"],
        ["R1", "R1", "R1", "R2", "R2", "R2"],
        ["R1", "R1", "R1", "R2", "R2", "."],  # R2 missing 1 corner cell -> non-rectangular flag
    ]


def test_floorplan_extraction_missing_scale_and_ambiguity_flags():
    res = extract_floorplan_from_grid(
        _sample_grid(),
        px_per_m=None,
        cell_px=20.0,
        opening_hints=[("R1", 0, 40.0)],
    )
    assert res.requires_human_review is True
    assert res.scale.is_valid is False
    assert "MISSING_OR_INVALID_SCALE" in res.ambiguity_flags
    assert "NON_RECTANGULAR_ROOM_APPROXIMATION" in res.ambiguity_flags
    assert "UNSCALED_DIMENSIONS" in res.ambiguity_flags
    assert res.rooms[0].area_m2 is None
    assert res.openings[0].width_m is None

    # Cannot build metric proposal without valid scale or human override
    with pytest.raises(ValueError, match="px_per_m"):
        build_geometry_proposal_from_floorplan(
            res,
            proposal_id="p-1",
            building_name="Unscaled Draft",
            archetype="apartment",
        )


def test_floorplan_extraction_and_confirmation_gate():
    extraction, schema = extract_floorplan_draft(
        _sample_grid(),
        px_per_m=20.0,
        cell_px=20.0,
        opening_hints=[("R1", 0, 40.0)],
    )
    assert schema.scale_valid is True
    assert schema.requires_human_review is True
    r1 = next(r for r in schema.rooms if r.room_id == "R1")
    assert math.isclose(r1.width_m, 3.0)
    assert math.isclose(r1.height_m, 4.0)
    assert math.isclose(r1.area_m2, 12.0)

    # Unconfirmed proposal must be blocked by Phase 3 confirmation gate
    unconfirmed_prop = build_geometry_proposal_from_floorplan(
        extraction,
        proposal_id="p-2",
        building_name="Dhaka Walkup",
        archetype="apartment",
        overrides=FloorplanHumanOverrides(confirmed=False),
    )
    assert unconfirmed_prop.is_confirmed is False
    with pytest.raises(ValueError, match="explicitly confirmed"):
        confirm_building_geometry(unconfirmed_prop, building_id="b-1")

    # Confirmed human override promotes to ConfirmedBuildingGeometry + summary
    summary = confirm_floorplan_to_building(
        extraction,
        proposal_id="p-2",
        building_id="b-dhaka-fp",
        building_name="Dhaka Walkup",
        overrides=FloorplanHumanOverridesSchema(
            confirmed=True,
            ceiling_height_m_override=3.2,
            room_label_overrides={"R1": "Living", "R2": "Bedroom"},
            archetype=Archetype.APARTMENT,
        ),
    )
    assert summary.is_confirmed is True
    assert math.isclose(summary.total_floor_area_m2, 24.0)
    assert "R2" in summary.neighbors["R1"]
    assert summary.total_opening_area_m2 > 0.0
