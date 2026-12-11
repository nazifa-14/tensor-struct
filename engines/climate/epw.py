from dataclasses import dataclass, field
import hashlib
import math
from pathlib import Path

# Standard EPW missing value sentinels by field family
_TEMP_SENTINEL = 99.9
_PCT_SENTINEL = 999.0
_RAD_SENTINEL = 9999.0
_WIND_SPD_SENTINEL = 999.0
_WIND_DIR_SENTINEL = 999.0


@dataclass(frozen=True)
class WeatherProvenance:
    source: str
    period: str
    weather_sha256: str
    retrieved_at: str | None = None
    license: str | None = None
    station_name: str | None = None


@dataclass(frozen=True)
class WeatherHourRecord:
    timestamp_iso: str
    dry_bulb_degc: float | None
    dew_point_degc: float | None
    relative_humidity_pct: float | None
    ghi_w_m2: float | None
    dni_w_m2: float | None
    dhi_w_m2: float | None
    wind_speed_m_s: float | None
    wind_direction_deg: float | None
    missing_flags: tuple[str, ...] = ()


@dataclass(frozen=True)
class EPWDataset:
    station_name: str
    country: str
    latitude_deg: float
    longitude_deg: float
    timezone_offset_hr: float
    elevation_m: float
    provenance: WeatherProvenance
    records: tuple[WeatherHourRecord, ...]
    missing_counts: dict[str, int] = field(default_factory=dict)
    missingness_frac: float = 0.0


def _parse_metric(raw: str, sentinel: float, field_name: str, missing: list[str]) -> float | None:
    try:
        val = float(raw.strip())
    except ValueError:
        missing.append(field_name)
        return None
    if not math.isfinite(val) or math.isclose(val, sentinel, abs_tol=1e-6):
        missing.append(field_name)
        return None
    return val


def parse_epw_text(
    text: str,
    *,
    source: str = "epw_file",
    period: str | None = None,
    retrieved_at: str | None = None,
    license: str | None = None,
) -> EPWDataset:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if len(lines) < 9:
        raise ValueError("EPW text too short: missing header or hourly records")

    loc = lines[0].split(",")
    if len(loc) < 10 or loc[0].strip().upper() != "LOCATION":
        raise ValueError("Invalid EPW LOCATION header")

    station_name = loc[1].strip()
    country = loc[3].strip()
    latitude_deg = float(loc[6].strip())
    longitude_deg = float(loc[7].strip())
    timezone_offset_hr = float(loc[8].strip())
    elevation_m = float(loc[9].strip())

    # Data rows start after the 8-line EPW header
    data_lines = lines[8:]
    records: list[WeatherHourRecord] = []
    missing_counts: dict[str, int] = {}
    total_cells = 0
    missing_cells = 0
    years: set[int] = set()

    for row in data_lines:
        cols = row.split(",")
        if len(cols) < 22:
            raise ValueError(f"Invalid EPW data row (expected >=22 cols, got {len(cols)})")

        yr = int(cols[0].strip())
        mo = int(cols[1].strip())
        dy = int(cols[2].strip())
        hr = int(cols[3].strip())
        years.add(yr)
        # EPW hours are 1..24; represent as 00..23 ISO timestamp for pvlib compatibility
        iso_hr = max(0, min(23, hr - 1))
        ts_iso = f"{yr:04d}-{mo:02d}-{dy:02d}T{iso_hr:02d}:00:00"

        missing: list[str] = []
        dry_bulb = _parse_metric(cols[6], _TEMP_SENTINEL, "dry_bulb_degc", missing)
        dew_point = _parse_metric(cols[7], _TEMP_SENTINEL, "dew_point_degc", missing)
        rh = _parse_metric(cols[8], _PCT_SENTINEL, "relative_humidity_pct", missing)
        ghi = _parse_metric(cols[13], _RAD_SENTINEL, "ghi_w_m2", missing)
        dni = _parse_metric(cols[14], _RAD_SENTINEL, "dni_w_m2", missing)
        dhi = _parse_metric(cols[15], _RAD_SENTINEL, "dhi_w_m2", missing)
        wind_dir = _parse_metric(cols[20], _WIND_DIR_SENTINEL, "wind_direction_deg", missing)
        wind_spd = _parse_metric(cols[21], _WIND_SPD_SENTINEL, "wind_speed_m_s", missing)

        total_cells += 8
        missing_cells += len(missing)
        for m in missing:
            missing_counts[m] = missing_counts.get(m, 0) + 1

        records.append(
            WeatherHourRecord(
                timestamp_iso=ts_iso,
                dry_bulb_degc=dry_bulb,
                dew_point_degc=dew_point,
                relative_humidity_pct=rh,
                ghi_w_m2=ghi,
                dni_w_m2=dni,
                dhi_w_m2=dhi,
                wind_speed_m_s=wind_spd,
                wind_direction_deg=wind_dir,
                missing_flags=tuple(missing),
            )
        )

    sha256 = hashlib.sha256(text.encode("utf-8")).hexdigest()
    inferred_period = period or (f"{min(years)}-{max(years)}" if years else "unknown")
    provenance = WeatherProvenance(
        source=source,
        period=inferred_period,
        weather_sha256=sha256,
        retrieved_at=retrieved_at,
        license=license,
        station_name=station_name,
    )
    missingness_frac = (missing_cells / total_cells) if total_cells > 0 else 0.0

    return EPWDataset(
        station_name=station_name,
        country=country,
        latitude_deg=latitude_deg,
        longitude_deg=longitude_deg,
        timezone_offset_hr=timezone_offset_hr,
        elevation_m=elevation_m,
        provenance=provenance,
        records=tuple(records),
        missing_counts=missing_counts,
        missingness_frac=missingness_frac,
    )


def parse_epw_file(
    path: Path,
    *,
    source: str | None = None,
    period: str | None = None,
    retrieved_at: str | None = None,
    license: str | None = None,
) -> EPWDataset:
    text = path.read_text(encoding="utf-8")
    return parse_epw_text(
        text,
        source=source or str(path),
        period=period,
        retrieved_at=retrieved_at,
        license=license,
    )
