from geoalchemy2 import Geometry

from backend.db import Base, Building, ClimateProfile, Intervention, OptimizationRun, Zone


def test_metadata_tables_registered():
    expected = {"buildings", "zones", "climate_profiles", "interventions", "optimization_runs"}
    assert expected.issubset(set(Base.metadata.tables.keys()))


def test_geometry_columns_and_srid():
    bldg_geom = Building.__table__.c.location.type
    climate_geom = ClimateProfile.__table__.c.location.type
    assert isinstance(bldg_geom, Geometry)
    assert bldg_geom.srid == 4326
    assert isinstance(climate_geom, Geometry)
    assert climate_geom.srid == 4326


def test_v2_columns_and_relationships():
    climate_cols = set(ClimateProfile.__table__.c.keys())
    assert {"design_dry_bulb_degc", "design_wet_bulb_degc", "annual_cooling_degree_days_k_delta"}.issubset(
        climate_cols
    )
    intervention_cols = set(Intervention.__table__.c.keys())
    assert {
        "cost_per_m2_min_bdt",
        "cost_per_m2_likely_bdt",
        "cost_per_m2_max_bdt",
        "solar_reflectance_frac",
        "cost_provenance",
    }.issubset(intervention_cols)

    bldg = Building(
        name="Uttara School",
        archetype="classroom",
        gross_floor_area_m2=600.0,
        roof_area_m2=300.0,
        wall_area_m2=420.0,
        floors=2,
        orientation_deg=90.0,
        window_to_wall_ratio_pct=30.0,
        u_value_wall_w_m2k=2.2,
        u_value_roof_w_m2k=2.8,
        u_value_window_w_m2k=5.4,
        confidence_score=0.82,
        uncertainty_metadata={"assumptions": ["250mm brick wall"]},
    )
    zone = Zone(
        name="Grade 6 Room",
        archetype="classroom",
        floor_area_m2=60.0,
        confidence_score=0.82,
        uncertainty_metadata={},
    )
    bldg.zones.append(zone)
    run = OptimizationRun(
        budget_bdt=200000.0,
        total_cost_min_bdt=85000.0,
        total_cost_likely_bdt=96000.0,
        total_cost_max_bdt=110000.0,
        projected_cooling_reduction_pct=19.5,
        projected_peak_temp_drop_k_delta=2.1,
        selected_interventions=[{"code": "COOL_ROOF", "likely_bdt": 96000.0}],
        confidence_score=0.78,
        uncertainty_metadata={},
    )
    bldg.optimization_runs.append(run)

    assert len(bldg.zones) == 1
    assert bldg.zones[0].building is bldg
    assert len(bldg.optimization_runs) == 1
