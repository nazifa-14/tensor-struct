from pathlib import Path

from backend.schemas.climate import (
    ScenarioMorphSummarySchema,
    SolarExposureSchema,
    VentilationAssessmentSchema,
    VentilationContextSchema,
    WeatherProvenanceSchema,
)
from backend.schemas.common import UncertaintyMetadata
from engines.climate import (
    EPWDataset,
    WeatherCache,
    compute_solar_position,
    compute_surface_irradiance,
    morph_weather_scenario,
    parse_epw_file,
)
from engines.site import (
    SiteObstruction,
    VentilationContextInput,
    assess_ventilation_context,
    compute_shading_frac,
    compute_surface_exposure,
)


def ingest_epw_with_cache(
    epw_path: Path,
    *,
    cache_dir: Path,
    cache_key: str,
    source: str,
    period: str | None = None,
    license: str | None = None,
) -> tuple[EPWDataset, WeatherProvenanceSchema]:
    cache = WeatherCache(cache_dir)
    dataset = cache.get(cache_key)
    if dataset is None:
        dataset = cache.put_epw_file(
            cache_key, epw_path, source=source, period=period, license=license
        )
    prov = WeatherProvenanceSchema(
        source=dataset.provenance.source,
        period=dataset.provenance.period,
        weather_sha256=dataset.provenance.weather_sha256,
        retrieved_at=dataset.provenance.retrieved_at,
        license=dataset.provenance.license,
        station_name=dataset.provenance.station_name,
        missingness_frac=dataset.missingness_frac,
        missing_counts=dataset.missing_counts,
    )
    return dataset, prov


def evaluate_surface_solar_exposure(
    *,
    surface_name: str,
    surface_area_m2: float,
    tilt_deg: float,
    surface_azimuth_deg: float,
    latitude_deg: float,
    longitude_deg: float,
    timestamp_iso: str,
    ghi_w_m2: float,
    dni_w_m2: float,
    dhi_w_m2: float,
    albedo_frac: float = 0.2,
    timezone_offset_hr: float = 6.0,
    obstructions: list[SiteObstruction] | None = None,
    overhang_depth_m: float = 0.0,
) -> SolarExposureSchema:
    solpos = compute_solar_position(
        latitude_deg=latitude_deg,
        longitude_deg=longitude_deg,
        timestamps_iso=[timestamp_iso],
        timezone_offset_hr=timezone_offset_hr,
    )[0]
    poa = compute_surface_irradiance(
        surface_name=surface_name,
        tilt_deg=tilt_deg,
        surface_azimuth_deg=surface_azimuth_deg,
        latitude_deg=latitude_deg,
        longitude_deg=longitude_deg,
        timestamp_iso=timestamp_iso,
        ghi_w_m2=ghi_w_m2,
        dni_w_m2=dni_w_m2,
        dhi_w_m2=dhi_w_m2,
        albedo_frac=albedo_frac,
        timezone_offset_hr=timezone_offset_hr,
    )
    shaded_frac = compute_shading_frac(
        solar_elevation_deg=solpos.elevation_deg,
        solar_azimuth_deg=solpos.azimuth_deg,
        obstructions=obstructions,
        overhang_depth_m=overhang_depth_m,
    )
    exposure = compute_surface_exposure(
        surface_name=surface_name,
        gross_area_m2=surface_area_m2,
        poa_global_w_m2=poa.poa_global_w_m2,
        shaded_frac=shaded_frac,
    )
    return SolarExposureSchema(
        surface_name=surface_name,
        timestamp_iso=timestamp_iso,
        solar_zenith_deg=solpos.apparent_zenith_deg,
        solar_azimuth_deg=solpos.azimuth_deg,
        poa_global_w_m2=poa.poa_global_w_m2,
        shaded_frac=exposure.shaded_frac,
        net_irradiance_w_m2=exposure.net_irradiance_w_m2,
        uncertainty=UncertaintyMetadata(
            confidence_score=0.85,
            assumptions=["pvlib isotropic sky POA model", "geometric shading"],
            data_source="pvlib",
        ),
    )


def build_morphed_scenario(
    epw_path: Path,
    *,
    scenario_name: str,
    delta_dry_bulb_k_delta: float,
    delta_rh_pct: float = 0.0,
) -> ScenarioMorphSummarySchema:
    dataset = parse_epw_file(epw_path, source=str(epw_path))
    morphed = morph_weather_scenario(
        dataset,
        scenario_name=scenario_name,
        delta_dry_bulb_k_delta=delta_dry_bulb_k_delta,
        delta_rh_pct=delta_rh_pct,
    )
    prov = WeatherProvenanceSchema(
        source=dataset.provenance.source,
        period=dataset.provenance.period,
        weather_sha256=dataset.provenance.weather_sha256,
        retrieved_at=dataset.provenance.retrieved_at,
        license=dataset.provenance.license,
        station_name=dataset.provenance.station_name,
        missingness_frac=dataset.missingness_frac,
        missing_counts=dataset.missing_counts,
    )
    return ScenarioMorphSummarySchema(
        scenario_name=morphed.scenario_name,
        delta_dry_bulb_k_delta=morphed.delta_dry_bulb_k_delta,
        delta_rh_pct=morphed.delta_rh_pct,
        record_count=len(morphed.records),
        base_provenance=prov,
        note=morphed.note,
        uncertainty=UncertaintyMetadata(
            confidence_score=0.7,
            assumptions=["Uniform delta morphing applied to EPW baseline"],
            data_source="epw_delta_morph",
        ),
    )


def evaluate_ventilation(ctx: VentilationContextSchema) -> VentilationAssessmentSchema:
    res = assess_ventilation_context(
        VentilationContextInput(
            outdoor_dry_bulb_degc=ctx.outdoor_dry_bulb_degc,
            indoor_dry_bulb_degc=ctx.indoor_dry_bulb_degc,
            relative_humidity_pct=ctx.relative_humidity_pct,
            aqi_us=ctx.aqi_us,
            ambient_noise_dba=ctx.ambient_noise_dba,
            wind_speed_m_s=ctx.wind_speed_m_s,
        )
    )
    return VentilationAssessmentSchema(
        suitable_for_natural_ventilation=res.suitable_for_natural_ventilation,
        flags=list(res.flags),
        cooling_potential_k_delta=res.cooling_potential_k_delta,
        missing_inputs=list(res.missing_inputs),
        uncertainty=UncertaintyMetadata(
            confidence_score=0.9 if not res.missing_inputs else 0.5,
            assumptions=["Threshold-based microclimate suitability check"],
            data_source="site_context_rules",
        ),
    )
