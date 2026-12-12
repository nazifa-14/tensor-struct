import csv
from dataclasses import dataclass, field
from datetime import datetime
import hashlib
import io
import math


@dataclass(frozen=True)
class SensorReading:
    timestamp_iso: str
    indoor_air_degc: float | None
    relative_humidity_pct: float | None = None
    missing_flags: tuple[str, ...] = ()


@dataclass(frozen=True)
class SensorDataset:
    sensor_id: str
    source: str
    data_sha256: str
    records: tuple[SensorReading, ...]
    missing_counts: dict[str, int] = field(default_factory=dict)
    missingness_frac: float = 0.0
    gap_count: int = 0
    quality_flags: tuple[str, ...] = ()


def _parse_optional_float(
    raw: str | None,
    *,
    field_name: str,
    lo: float,
    hi: float,
    missing: list[str],
) -> float | None:
    if raw is None or not raw.strip():
        missing.append(field_name)
        return None
    try:
        val = float(raw.strip())
    except ValueError:
        missing.append(field_name)
        return None
    if not math.isfinite(val) or val < lo or val > hi or math.isclose(val, 999.9, abs_tol=1e-6):
        missing.append(field_name)
        return None
    return val


def parse_sensor_csv(
    csv_text: str,
    *,
    sensor_id: str = "sensor-1",
    source: str = "csv_upload",
    expected_step_hours: float = 1.0,
) -> SensorDataset:
    """Parse and validate sensor CSV without silently interpolating missing values or gaps."""
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    if not reader.fieldnames or "timestamp_iso" not in reader.fieldnames or "indoor_air_degc" not in reader.fieldnames:
        raise ValueError("Sensor CSV requires 'timestamp_iso' and 'indoor_air_degc' columns")

    has_rh = "relative_humidity_pct" in reader.fieldnames
    records: list[SensorReading] = []
    missing_counts: dict[str, int] = {}
    total_cells = 0
    missing_cells = 0
    gap_count = 0
    quality_flags: list[str] = []
    prev_dt: datetime | None = None

    for row in reader:
        ts_raw = (row.get("timestamp_iso") or "").strip()
        if not ts_raw:
            raise ValueError("Empty timestamp_iso in sensor CSV")
        dt = datetime.fromisoformat(ts_raw)
        if prev_dt is not None:
            delta_hr = (dt - prev_dt).total_seconds() / 3600.0
            if delta_hr <= 0.0:
                raise ValueError(f"Non-increasing timestamp_iso: {ts_raw}")
            if delta_hr > expected_step_hours * 1.5:
                gap_count += 1
        prev_dt = dt

        missing: list[str] = []
        temp = _parse_optional_float(
            row.get("indoor_air_degc"),
            field_name="indoor_air_degc",
            lo=-50.0,
            hi=70.0,
            missing=missing,
        )
        total_cells += 1
        rh = None
        if has_rh:
            rh = _parse_optional_float(
                row.get("relative_humidity_pct"),
                field_name="relative_humidity_pct",
                lo=0.0,
                hi=100.0,
                missing=missing,
            )
            total_cells += 1

        missing_cells += len(missing)
        for m in missing:
            missing_counts[m] = missing_counts.get(m, 0) + 1

        records.append(
            SensorReading(
                timestamp_iso=ts_raw,
                indoor_air_degc=temp,
                relative_humidity_pct=rh,
                missing_flags=tuple(missing),
            )
        )

    if not records:
        raise ValueError("Sensor CSV contains no data rows")
    if gap_count > 0:
        quality_flags.append("TIME_GAP_DETECTED")
    if missing_cells > 0:
        quality_flags.append("MISSING_VALUES_PRESENT")

    sha256 = hashlib.sha256(csv_text.encode("utf-8")).hexdigest()
    return SensorDataset(
        sensor_id=sensor_id,
        source=source,
        data_sha256=sha256,
        records=tuple(records),
        missing_counts=missing_counts,
        missingness_frac=(missing_cells / total_cells) if total_cells > 0 else 0.0,
        gap_count=gap_count,
        quality_flags=tuple(quality_flags),
    )
