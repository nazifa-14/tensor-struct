from pathlib import Path

from backend.app import main as app_main
from backend.schemas.runs import RunSubmitRequestSchema
from backend.services.run_store import RunStore

ROOT = Path(__file__).resolve().parents[1]


def test_stored_run_report_endpoint_contract(tmp_path, monkeypatch):
    store = RunStore(f"sqlite:///{(tmp_path / 'runs.db').as_posix()}")
    monkeypatch.setattr(app_main, "_default_store", store)

    created = app_main.create_stored_run(
        RunSubmitRequestSchema(
            run_kind="thermal_rc",
            seed=42,
            payload={"zone": "dhaka-1", "assumptions": ["2R2C RCC mass"]},
        )
    )
    report = app_main.get_stored_run_report(created.run_id)
    assert report["run_id"] == created.run_id
    assert report["input_sha256"] == created.input_sha256
    assert report["output_sha256"] == created.output_sha256
    assert report["catalog_version"] == "1.0.0"
    assert report["scenario_tag"] == "scenario_not_forecast"
    assert "assumptions" in report and "limitations" in report and "uncertainty" in report


def test_frontend_wiring_and_illustrative_disclaimer():
    page_tsx = (ROOT / "frontend" / "src" / "app" / "page.tsx").read_text(encoding="utf-8")
    demo_tsx = (ROOT / "frontend" / "src" / "components" / "BuildingDemo3D.tsx").read_text(encoding="utf-8")
    editor_tsx = (ROOT / "frontend" / "src" / "components" / "GeometryEditor.tsx").read_text(encoding="utf-8")

    assert "/api/v1/runs" in page_tsx
    assert "GeometryEditor" in page_tsx
    assert "Export HTML Report" in page_tsx
    assert "Illustrative Preview (Mock Data" in demo_tsx
    assert "Unconfirmed Draft" in editor_tsx
