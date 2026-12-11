from dataclasses import dataclass
import math


@dataclass(frozen=True)
class SiteObstruction:
    obstruction_height_m: float
    distance_m: float
    azimuth_deg: float
    half_width_deg: float = 45.0


@dataclass(frozen=True)
class SurfaceExposureResult:
    surface_name: str
    gross_area_m2: float
    shaded_frac: float
    exposed_area_m2: float
    net_irradiance_w_m2: float
    net_solar_gain_w: float


def _angular_diff_deg(a_deg: float, b_deg: float) -> float:
    diff = abs(a_deg - b_deg) % 360.0
    return min(diff, 360.0 - diff)


def compute_shading_frac(
    *,
    solar_elevation_deg: float,
    solar_azimuth_deg: float,
    obstructions: list[SiteObstruction] | None = None,
    overhang_depth_m: float = 0.0,
    window_height_m: float = 1.5,
) -> float:
    """Compute geometric shading fraction (0.0-1.0) from horizon obstructions and overhangs."""
    if solar_elevation_deg <= 0.0:
        return 1.0

    shaded_frac = 0.0
    for obs in obstructions or []:
        if obs.distance_m <= 0.0 or obs.obstruction_height_m <= 0.0:
            continue
        if _angular_diff_deg(solar_azimuth_deg, obs.azimuth_deg) <= obs.half_width_deg:
            horizon_angle_deg = math.degrees(math.atan2(obs.obstruction_height_m, obs.distance_m))
            if solar_elevation_deg <= horizon_angle_deg:
                return 1.0

    if overhang_depth_m > 0.0 and window_height_m > 0.0:
        shadow_drop_m = overhang_depth_m * math.tan(math.radians(solar_elevation_deg))
        shaded_frac = max(shaded_frac, min(1.0, shadow_drop_m / window_height_m))

    return max(0.0, min(1.0, shaded_frac))


def compute_surface_exposure(
    *,
    surface_name: str,
    gross_area_m2: float,
    poa_global_w_m2: float,
    shaded_frac: float,
    diffuse_floor_frac: float = 0.25,
) -> SurfaceExposureResult:
    if gross_area_m2 < 0.0:
        raise ValueError("gross_area_m2 must be non-negative")
    clamped_shade = max(0.0, min(1.0, shaded_frac))
    exposed_area_m2 = gross_area_m2 * (1.0 - clamped_shade)
    # Shaded portion still receives diffuse sky fraction
    effective_irradiance_frac = (1.0 - clamped_shade) + clamped_shade * diffuse_floor_frac
    net_irradiance_w_m2 = max(0.0, poa_global_w_m2) * min(1.0, effective_irradiance_frac)
    return SurfaceExposureResult(
        surface_name=surface_name,
        gross_area_m2=gross_area_m2,
        shaded_frac=clamped_shade,
        exposed_area_m2=exposed_area_m2,
        net_irradiance_w_m2=net_irradiance_w_m2,
        net_solar_gain_w=gross_area_m2 * net_irradiance_w_m2,
    )
