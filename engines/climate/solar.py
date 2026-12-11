from dataclasses import dataclass
from datetime import timedelta, timezone

import pandas as pd
import pvlib


@dataclass(frozen=True)
class SolarPositionResult:
    timestamp_iso: str
    apparent_zenith_deg: float
    azimuth_deg: float
    elevation_deg: float


@dataclass(frozen=True)
class SurfaceIrradianceResult:
    surface_name: str
    tilt_deg: float
    surface_azimuth_deg: float
    poa_global_w_m2: float
    poa_direct_w_m2: float
    poa_diffuse_w_m2: float


def _to_tz_index(timestamps_iso: list[str], timezone_offset_hr: float) -> pd.DatetimeIndex:
    tz = timezone(timedelta(hours=timezone_offset_hr))
    dt = pd.to_datetime(timestamps_iso)
    return dt.tz_localize(tz)


def compute_solar_position(
    *,
    latitude_deg: float,
    longitude_deg: float,
    timestamps_iso: list[str],
    timezone_offset_hr: float = 6.0,
) -> list[SolarPositionResult]:
    times = _to_tz_index(timestamps_iso, timezone_offset_hr)
    solpos = pvlib.solarposition.get_solarposition(times, latitude_deg, longitude_deg)
    results: list[SolarPositionResult] = []
    for ts_iso, (_, row) in zip(timestamps_iso, solpos.iterrows()):
        results.append(
            SolarPositionResult(
                timestamp_iso=ts_iso,
                apparent_zenith_deg=float(row["apparent_zenith"]),
                azimuth_deg=float(row["azimuth"]),
                elevation_deg=float(row["apparent_elevation"]),
            )
        )
    return results


def compute_surface_irradiance(
    *,
    surface_name: str,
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
) -> SurfaceIrradianceResult:
    solpos = compute_solar_position(
        latitude_deg=latitude_deg,
        longitude_deg=longitude_deg,
        timestamps_iso=[timestamp_iso],
        timezone_offset_hr=timezone_offset_hr,
    )[0]
    poa = pvlib.irradiance.get_total_irradiance(
        surface_tilt=tilt_deg,
        surface_azimuth=surface_azimuth_deg,
        solar_zenith=solpos.apparent_zenith_deg,
        solar_azimuth=solpos.azimuth_deg,
        dni=dni_w_m2,
        ghi=ghi_w_m2,
        dhi=dhi_w_m2,
        albedo=albedo_frac,
    )
    return SurfaceIrradianceResult(
        surface_name=surface_name,
        tilt_deg=tilt_deg,
        surface_azimuth_deg=surface_azimuth_deg,
        poa_global_w_m2=max(0.0, float(poa["poa_global"])),
        poa_direct_w_m2=max(0.0, float(poa["poa_direct"])),
        poa_diffuse_w_m2=max(0.0, float(poa["poa_diffuse"])),
    )
