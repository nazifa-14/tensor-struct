from dataclasses import dataclass

from .epw import EPWDataset, WeatherHourRecord, WeatherProvenance


@dataclass(frozen=True)
class MorphedScenarioDataset:
    scenario_name: str
    scenario_tag: str
    is_scenario: bool
    delta_dry_bulb_k_delta: float
    delta_rh_pct: float
    base_provenance: WeatherProvenance
    records: tuple[WeatherHourRecord, ...]
    note: str


def morph_weather_scenario(
    dataset: EPWDataset,
    *,
    scenario_name: str,
    delta_dry_bulb_k_delta: float,
    delta_rh_pct: float = 0.0,
    note: str = "Synthetic stress/future scenario; not a weather forecast.",
) -> MorphedScenarioDataset:
    """Apply documented delta morphing while preserving missing-data flags."""
    morphed_records: list[WeatherHourRecord] = []
    for rec in dataset.records:
        new_db = (
            rec.dry_bulb_degc + delta_dry_bulb_k_delta
            if rec.dry_bulb_degc is not None
            else None
        )
        new_rh = (
            max(0.0, min(100.0, rec.relative_humidity_pct + delta_rh_pct))
            if rec.relative_humidity_pct is not None
            else None
        )
        morphed_records.append(
            WeatherHourRecord(
                timestamp_iso=rec.timestamp_iso,
                dry_bulb_degc=new_db,
                dew_point_degc=rec.dew_point_degc,
                relative_humidity_pct=new_rh,
                ghi_w_m2=rec.ghi_w_m2,
                dni_w_m2=rec.dni_w_m2,
                dhi_w_m2=rec.dhi_w_m2,
                wind_speed_m_s=rec.wind_speed_m_s,
                wind_direction_deg=rec.wind_direction_deg,
                missing_flags=rec.missing_flags,
            )
        )

    return MorphedScenarioDataset(
        scenario_name=scenario_name,
        scenario_tag="scenario_not_forecast",
        is_scenario=True,
        delta_dry_bulb_k_delta=delta_dry_bulb_k_delta,
        delta_rh_pct=delta_rh_pct,
        base_provenance=dataset.provenance,
        records=tuple(morphed_records),
        note=note,
    )
