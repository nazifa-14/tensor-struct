from datetime import datetime, timezone
import uuid

from geoalchemy2 import Geometry
from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


class Building(Base):
    __tablename__ = "buildings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    archetype: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    location: Mapped[object | None] = mapped_column(Geometry("POINT", srid=4326), nullable=True)
    gross_floor_area_m2: Mapped[float] = mapped_column(Float, nullable=False)
    roof_area_m2: Mapped[float] = mapped_column(Float, nullable=False)
    wall_area_m2: Mapped[float] = mapped_column(Float, nullable=False)
    floors: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    orientation_deg: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    window_to_wall_ratio_pct: Mapped[float] = mapped_column(Float, nullable=False, default=25.0)
    u_value_wall_w_m2k: Mapped[float] = mapped_column(Float, nullable=False)
    u_value_roof_w_m2k: Mapped[float] = mapped_column(Float, nullable=False)
    u_value_window_w_m2k: Mapped[float] = mapped_column(Float, nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    uncertainty_metadata: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    zones: Mapped[list["Zone"]] = relationship(
        back_populates="building", cascade="all, delete-orphan"
    )
    optimization_runs: Mapped[list["OptimizationRun"]] = relationship(
        back_populates="building", cascade="all, delete-orphan"
    )


class Zone(Base):
    __tablename__ = "zones"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    building_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    archetype: Mapped[str] = mapped_column(String(32), nullable=False)
    floor_area_m2: Mapped[float] = mapped_column(Float, nullable=False)
    ceiling_height_m: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    window_to_wall_ratio_pct: Mapped[float] = mapped_column(Float, nullable=False, default=25.0)
    orientation_deg: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    occupancy_density_m2_per_person: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    uncertainty_metadata: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    building: Mapped["Building"] = relationship(back_populates="zones")


class ClimateProfile(Base):
    __tablename__ = "climate_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    station_name: Mapped[str] = mapped_column(String(120), nullable=False)
    region: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    location: Mapped[object | None] = mapped_column(Geometry("POINT", srid=4326), nullable=True)
    design_dry_bulb_degc: Mapped[float] = mapped_column(Float, nullable=False)
    design_wet_bulb_degc: Mapped[float] = mapped_column(Float, nullable=False)
    annual_cooling_degree_days_k_delta: Mapped[float] = mapped_column(Float, nullable=False)
    peak_solar_irradiance_w_m2: Mapped[float] = mapped_column(Float, nullable=False)
    prevailing_wind_deg: Mapped[float] = mapped_column(Float, nullable=False, default=180.0)
    relative_humidity_pct: Mapped[float] = mapped_column(Float, nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    uncertainty_metadata: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class Intervention(Base):
    __tablename__ = "interventions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    material_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    cost_per_m2_min_bdt: Mapped[float] = mapped_column(Float, nullable=False)
    cost_per_m2_likely_bdt: Mapped[float] = mapped_column(Float, nullable=False)
    cost_per_m2_max_bdt: Mapped[float] = mapped_column(Float, nullable=False)
    fixed_cost_min_bdt: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    fixed_cost_likely_bdt: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    fixed_cost_max_bdt: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cost_provenance: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    target_u_value_w_m2k: Mapped[float | None] = mapped_column(Float, nullable=True)
    solar_reflectance_frac: Mapped[float | None] = mapped_column(Float, nullable=True)
    estimated_cooling_reduction_pct: Mapped[float] = mapped_column(Float, nullable=False)
    applicable_archetypes: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    uncertainty_metadata: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class OptimizationRun(Base):
    __tablename__ = "optimization_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    building_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    budget_bdt: Mapped[float] = mapped_column(Float, nullable=False)
    total_cost_min_bdt: Mapped[float] = mapped_column(Float, nullable=False)
    total_cost_likely_bdt: Mapped[float] = mapped_column(Float, nullable=False)
    total_cost_max_bdt: Mapped[float] = mapped_column(Float, nullable=False)
    projected_cooling_reduction_pct: Mapped[float] = mapped_column(Float, nullable=False)
    projected_peak_temp_drop_k_delta: Mapped[float] = mapped_column(Float, nullable=False)
    selected_interventions: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    uncertainty_metadata: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    building: Mapped["Building"] = relationship(back_populates="optimization_runs")


class SimulationRunRecord(Base):
    __tablename__ = "simulation_runs"

    run_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    run_kind: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    input_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    output_sha256: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    weather_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    catalog_version: Mapped[str] = mapped_column(String(32), nullable=False, default="1.0.0")
    engine_versions: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    seed: Mapped[int] = mapped_column(Integer, nullable=False, default=42)
    is_scenario: Mapped[bool] = mapped_column(nullable=False, default=True)
    scenario_tag: Mapped[str] = mapped_column(String(64), nullable=False, default="scenario_not_forecast")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="completed")
    payload_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    result_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
