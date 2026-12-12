import json
from pathlib import Path

from fastapi import HTTPException
import pytest

from backend.app import main as app_main
from backend.schemas.building import GeometryProposalSchema, Point2DSchema, ZoneGeometrySchema
from backend.schemas.common import Archetype
from backend.schemas.runs import RunSubmitRequestSchema
from backend.services.run_store import RunStore
from engines.floorplan_cv import parse_occupancy_grid_geometry
from engines.interventions import BuildingContextForIntervention, CostBandBDT, InterventionCandidate
from engines.optimization import OptimizationConstraints, evaluate_robust_portfolios
from engines.thermal_rc import RCHourlyInput, RCZoneParams, humidity_ratio_from_rh

ROOT = Path(__file__).resolve().parents[1]


def test_demo_sensor_metadata_and_grid_parser_honesty():
    meta = json.loads(
        (ROOT / "data" / "samples" / "dhaka_apartment_sensor_log.meta.json").read_text(encoding="utf-8")
    )
    assert meta["is_real_logger_data"] is False
    assert "NOT real field logger data" in meta["label"]

    ext = parse_occupancy_grid_geometry([["R1", "R1"], ["R1", "R1"]], px_per_m=20.0)
    assert any("no raster image-to-grid CV model" in a for a in ext.assumptions)


def test_robust_optimizer_window_open_frac_and_mixed_comfort_flag():
    w_out = humidity_ratio_from_rh(33.0, 65.0)
    inputs = [
        RCHourlyInput(
            timestamp_iso=f"2025-05-15T{hr:02d}:00:00",
            outdoor_dry_bulb_degc=31.0,
            outdoor_humidity_ratio_kg_kg=w_out,
            solar_irradiance_w_m2=600.0 if 9 <= hr <= 15 else 0.0,
            ventilation_ach=2.0,
        )
        for hr in range(12)
    ]
    params = RCZoneParams("z", 100.0, 300.0, 300.0, 60.0, 7.0, 14_000_000.0)
    ctx = BuildingContextForIntervention("apartment", 100.0, 120.0, 20.0, 2.2, 2.9, True)
    cool = InterventionCandidate(
        "c1", "Cool", "reflective_coating", ("roof",), ("apartment",), CostBandBDT(200, 300, 400), solar_gain_reduction_frac=0.3
    )
    # 0.0 -> t_pma=31.0 (adaptive), +4.0 -> t_pma=35.0 (>33.5 setpoint fallback) -> mixed comfort warning!
    res = evaluate_robust_portfolios(
        params,
        inputs,
        ctx,
        [(cool,)],
        [0.0, 4.0],
        OptimizationConstraints(budget_bdt=100_000.0),
        window_open_fracs=[0.2, 1.0],
    )
    assert len(res) == 1
    assert "MIXED_ADAPTIVE_AND_SETPOINT_FALLBACK_COMFORT" in res[0].soft_warnings
    assert res[0].peak_spread_k_delta > 0.0


def test_server_side_is_confirmed_enforcement(tmp_path, monkeypatch):
    store = RunStore(f"sqlite:///{(tmp_path / 'runs.db').as_posix()}")
    monkeypatch.setattr(app_main, "_default_store", store)

    unconfirmed = GeometryProposalSchema(
        proposal_id="p1",
        name="Draft",
        archetype=Archetype.APARTMENT,
        zones=[
            ZoneGeometrySchema(
                zone_id="z1",
                name="Room",
                archetype=Archetype.APARTMENT,
                vertices=[
                    Point2DSchema(x_m=0, y_m=0),
                    Point2DSchema(x_m=4, y_m=0),
                    Point2DSchema(x_m=4, y_m=4),
                    Point2DSchema(x_m=0, y_m=4),
                    Point2DSchema(x_m=0, y_m=0),
                ],
            )
        ],
        is_confirmed=False,
        confidence_score=0.8,
    )
    with pytest.raises(HTTPException) as exc1:
        app_main.confirm_building_geometry_endpoint("b1", unconfirmed)
    assert exc1.value.status_code == 422

    confirmed = unconfirmed.model_copy(update={"is_confirmed": True})
    ok = app_main.confirm_building_geometry_endpoint("b1", confirmed)
    assert ok.is_confirmed is True

    with pytest.raises(HTTPException) as exc2:
        app_main.create_stored_run(
            RunSubmitRequestSchema(
                run_kind="thermal_rc",
                payload={"geometry_draft": {"isConfirmed": False}},
            )
        )
    assert exc2.value.status_code == 422
