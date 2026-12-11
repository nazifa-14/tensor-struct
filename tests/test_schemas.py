from pydantic import ValidationError
import pytest

from backend.schemas import (
    Archetype,
    BuildingSchema,
    ClimateProfileSchema,
    InterventionSchema,
    OptimizationRequestSchema,
    OptimizationResultSchema,
    SelectedInterventionSchema,
    UncertaintyMetadata,
    ZoneSchema,
)


def _uncertainty(score: float = 0.85) -> UncertaintyMetadata:
    return UncertaintyMetadata(
        confidence_score=score,
        uncertainty_pct=10.0,
        assumptions=["Baseline RCC construction"],
        data_source="field_survey",
    )


def test_archetype_enum_values():
    assert {a.value for a in Archetype} == {"apartment", "classroom", "office", "commercial"}


def test_uncertainty_bounds():
    with pytest.raises(ValidationError):
        _uncertainty(score=1.2)
    with pytest.raises(ValidationError):
        _uncertainty(score=-0.1)


def test_building_and_zone_schema():
    zone = ZoneSchema(
        name="Living Room",
        archetype=Archetype.APARTMENT,
        floor_area_m2=45.0,
        window_to_wall_ratio_pct=30.0,
        orientation_deg=180.0,
        uncertainty=_uncertainty(),
    )
    bldg = BuildingSchema(
        name="Mirpur Walkup",
        archetype=Archetype.APARTMENT,
        latitude_deg=23.8103,
        longitude_deg=90.4125,
        gross_floor_area_m2=450.0,
        roof_area_m2=150.0,
        wall_area_m2=360.0,
        floors=3,
        u_value_wall_w_m2k=2.4,
        u_value_roof_w_m2k=2.9,
        u_value_window_w_m2k=5.6,
        zones=[zone],
        uncertainty=_uncertainty(),
    )
    assert bldg.floors == 3
    assert bldg.zones[0].floor_area_m2 == 45.0


def test_climate_intervention_and_optimization_schemas():
    climate = ClimateProfileSchema(
        station_name="Dhaka BMD",
        region="dhaka",
        latitude_deg=23.77,
        longitude_deg=90.38,
        design_dry_bulb_c=36.5,
        design_wet_bulb_c=27.8,
        annual_cooling_degree_days_c=2850.0,
        peak_solar_irradiance_w_m2=920.0,
        relative_humidity_pct=74.0,
        uncertainty=_uncertainty(0.9),
    )
    assert climate.region == "dhaka"

    intervention = InterventionSchema(
        code="COOL_ROOF",
        name="Cool Roof Coating",
        category="reflective_coating",
        cost_per_m2_bdt=320.0,
        solar_reflectance_pct=82.0,
        estimated_cooling_reduction_pct=18.0,
        applicable_archetypes=[Archetype.APARTMENT, Archetype.CLASSROOM],
        uncertainty=_uncertainty(0.85),
    )
    assert intervention.cost_per_m2_bdt == 320.0

    req = OptimizationRequestSchema(
        building_id="bldg-1",
        budget_bdt=150000.0,
        target_cooling_reduction_pct=20.0,
        uncertainty=_uncertainty(0.8),
    )
    res = OptimizationResultSchema(
        building_id=req.building_id,
        budget_bdt=req.budget_bdt,
        total_cost_bdt=48000.0,
        remaining_budget_bdt=102000.0,
        projected_cooling_reduction_pct=18.0,
        projected_peak_temp_drop_c=2.3,
        selected_interventions=[
            SelectedInterventionSchema(
                code="COOL_ROOF",
                applied_area_m2=150.0,
                estimated_cost_bdt=48000.0,
                cooling_reduction_pct=18.0,
            )
        ],
        uncertainty=_uncertainty(0.8),
    )
    assert res.total_cost_bdt + res.remaining_budget_bdt == res.budget_bdt
