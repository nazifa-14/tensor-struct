import ast
from pathlib import Path

from backend.schemas.climate import VentilationContextSchema
from backend.services.climate_service import (
    build_morphed_scenario,
    evaluate_surface_solar_exposure,
    evaluate_ventilation,
    ingest_epw_with_cache,
)
from engines.climate import WeatherCache, morph_weather_scenario, parse_epw_file
from engines.site import SiteObstruction

ROOT = Path(__file__).resolve().parents[1]
DHAKA_EPW = ROOT / "data" / "samples" / "dhaka_sample.epw"


def test_engines_boundary_no_forbidden_imports():
    forbidden = {
        "backend",
        "frontend",
        "fastapi",
        "sqlalchemy",
        "geoalchemy2",
        "alembic",
        "httpx",
        "requests",
    }
    for py_file in (ROOT / "engines").rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in forbidden, f"{py_file}: {alias.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] not in forbidden, f"{py_file}: {node.module}"


def test_dhaka_epw_ingestion_cache_and_missingness(tmp_path):
    dataset, prov = ingest_epw_with_cache(
        DHAKA_EPW,
        cache_dir=tmp_path / "weather_cache",
        cache_key="dhaka_sample",
        source="bmd_tmyx_sample",
        period="2025",
        license="CC-BY-4.0",
    )
    assert dataset.station_name == "Dhaka_Tejgaon"
    assert len(prov.weather_sha256) == 64
    assert prov.missing_counts["dry_bulb_degc"] == 1
    assert prov.missing_counts["dni_w_m2"] == 1
    assert prov.missingness_frac > 0.0

    # Hour index 4 (hour 18) has intentional missing sentinels -> None + explicit flags
    rec_missing = dataset.records[4]
    assert rec_missing.dry_bulb_degc is None
    assert rec_missing.dni_w_m2 is None
    assert "dry_bulb_degc" in rec_missing.missing_flags
    assert "dni_w_m2" in rec_missing.missing_flags

    # Second read hits local cache with identical SHA256
    cached = WeatherCache(tmp_path / "weather_cache").get("dhaka_sample")
    assert cached is not None
    assert cached.provenance.weather_sha256 == prov.weather_sha256


def test_dhaka_pvlib_solar_and_site_exposure():
    roof = evaluate_surface_solar_exposure(
        surface_name="roof",
        surface_area_m2=150.0,
        tilt_deg=0.0,
        surface_azimuth_deg=180.0,
        latitude_deg=23.78,
        longitude_deg=90.38,
        timestamp_iso="2025-05-15T11:00:00",
        ghi_w_m2=910.0,
        dni_w_m2=690.0,
        dhi_w_m2=220.0,
    )
    assert roof.solar_zenith_deg < 20.0
    assert roof.poa_global_w_m2 > 800.0
    assert roof.shaded_frac == 0.0

    shaded_wall = evaluate_surface_solar_exposure(
        surface_name="west_wall",
        surface_area_m2=80.0,
        tilt_deg=90.0,
        surface_azimuth_deg=270.0,
        latitude_deg=23.78,
        longitude_deg=90.38,
        timestamp_iso="2025-05-15T15:00:00",
        ghi_w_m2=640.0,
        dni_w_m2=430.0,
        dhi_w_m2=210.0,
        obstructions=[SiteObstruction(obstruction_height_m=30.0, distance_m=15.0, azimuth_deg=265.0)],
    )
    assert shaded_wall.shaded_frac == 1.0
    assert shaded_wall.net_irradiance_w_m2 < shaded_wall.poa_global_w_m2


def test_dhaka_scenario_morphing_tagging():
    dataset = parse_epw_file(DHAKA_EPW, source="dhaka_sample")
    morphed = morph_weather_scenario(
        dataset,
        scenario_name="dhaka_2050_heatwave",
        delta_dry_bulb_k_delta=2.5,
        delta_rh_pct=-5.0,
    )
    assert morphed.is_scenario is True
    assert morphed.scenario_tag == "scenario_not_forecast"
    assert morphed.records[2].dry_bulb_degc == dataset.records[2].dry_bulb_degc + 2.5
    # Missing value must remain None (never silently filled)
    assert morphed.records[4].dry_bulb_degc is None

    summary = build_morphed_scenario(
        DHAKA_EPW,
        scenario_name="dhaka_2050_heatwave",
        delta_dry_bulb_k_delta=2.5,
    )
    assert summary.is_scenario is True
    assert summary.scenario_tag == "scenario_not_forecast"
    assert summary.record_count == 6


def test_dhaka_ventilation_context_flags():
    # Hot, polluted, noisy Dhaka afternoon -> unsuitable
    unsuitable = evaluate_ventilation(
        VentilationContextSchema(
            outdoor_dry_bulb_degc=35.8,
            indoor_dry_bulb_degc=32.0,
            relative_humidity_pct=56.0,
            aqi_us=165.0,
            ambient_noise_dba=72.0,
            wind_speed_m_s=2.5,
        )
    )
    assert unsuitable.suitable_for_natural_ventilation is False
    assert {
        "VENT_NO_COOLING_POTENTIAL",
        "VENT_HIGH_OUTDOOR_TEMP",
        "VENT_POOR_AQI",
        "VENT_HIGH_NOISE",
    }.issubset(set(unsuitable.flags))

    # Cool, clean, quiet night purge -> suitable
    suitable = evaluate_ventilation(
        VentilationContextSchema(
            outdoor_dry_bulb_degc=25.0,
            indoor_dry_bulb_degc=29.0,
            relative_humidity_pct=70.0,
            aqi_us=55.0,
            ambient_noise_dba=48.0,
            wind_speed_m_s=1.8,
        )
    )
    assert suitable.suitable_for_natural_ventilation is True
    assert suitable.flags == []
    assert suitable.cooling_potential_k_delta == 4.0
