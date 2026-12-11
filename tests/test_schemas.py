from datetime import date

from pydantic import ValidationError
import pytest

from backend.schemas import (
    Archetype,
    BuildingSchema,
    ClimateProfileSchema,
    CostRangeBDT,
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


def _cost_range(min_bdt: float, likely_bdt: float, max_bdt: float) -> CostRangeBDT:
    return CostRangeBDT(
        min_bdt=min_bdt,
        likely_bdt=likely_bdt,
        max_bdt=max_bdt,
        source="PWD 2025",
        updated_date=date(2026, 11, 15),
        region="dhaka",
        price_basis="per_m2_installed",
    )


def test_archetype_enum_values():
    assert {a.value for a in Archetype} == {"apartment", "classroom", "office", "commercial"}


def test_uncertainty_and_cost_range_bounds():
    with pytest.raises(ValidationError):
        _uncertainty(score=1.2)
    with pytest.raises(ValidationError):
        _cost_range(500.0, 400.0, 600.0)
    with pytest.raises(ValidationError):
        _cost_range(300.0, 400.0, 350.0)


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
        design_dry_bulb_degc=36.5,
        design_wet_bulb_degc=27.8,
        annual_cooling_degree_days_k_delta=2850.0,
        peak_solar_irradiance_w_m2=920.0,
        relative_humidity_pct=74.0,
        uncertainty=_uncertainty(0.9),
    )
    assert climate.design_dry_bulb_degc == 36.5

    intervention = InterventionSchema(
        code="COOL_ROOF",
        name="Cool Roof Coating",
        category="reflective_coating",
        cost_per_m2=_cost_range(285.0, 320.0, 365.0),
        solar_reflectance_frac=0.82,
        estimated_cooling_reduction_pct=18.0,
        applicable_archetypes=[Archetype.APARTMENT, Archetype.CLASSROOM],
        uncertainty=_uncertainty(0.85),
    )
    assert intervention.solar_reflectance_frac == 0.82

    req = OptimizationRequestSchema(
        building_id="bldg-1",
        budget_bdt=150000.0,
        target_cooling_reduction_pct=20.0,
        uncertainty=_uncertainty(0.8),
    )
    total_cost = _cost_range(42750.0, 48000.0, 54750.0)
    res = OptimizationResultSchema(
        building_id=req.building_id,
        budget_bdt=req.budget_bdt,
        total_cost_range_bdt=total_cost,
        remaining_likely_budget_bdt=req.budget_bdt - total_cost.likely_bdt,
        projected_cooling_reduction_pct=18.0,
        projected_peak_temp_drop_k_delta=2.3,
        selected_interventions=[
            SelectedInterventionSchema(
                code="COOL_ROOF",
                applied_area_m2=150.0,
                cost_range_bdt=total_cost,
                cooling_reduction_pct=18.0,
            )
        ],
        uncertainty=_uncertainty(0.8),
    )
    assert res.total_cost_range_bdt.likely_bdt + res.remaining_likely_budget_bdt == res.budget_bdt
