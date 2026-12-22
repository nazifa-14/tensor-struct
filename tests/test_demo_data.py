"""Staleness check: exported demo data must match the current engines, catalog and schemas."""
import json
from pathlib import Path

from backend.engine import run

DEMO = Path(__file__).resolve().parents[1] / "frontend" / "public" / "demo-data"


def load(name):
    return json.loads((DEMO / name).read_text(encoding="utf-8"))


def test_demo_data_is_fresh():
    gates = load("gates.json")
    assert gates["engine_versions"] == run.ENGINE_VERSIONS, "engines changed: run scripts/export_demo_data.py"
    assert gates["catalog_version"] == run.CATALOG["version"]
    for row in load("runs.json"):
        report = load(f"runs/{row['run_id']}.json")
        viz = load(f"viz/{row['run_id']}.json")
        assert report["schema_version"] == run.SCHEMA_VERSION and viz["schema_version"] == run.VIZ_SCHEMA_VERSION
        assert report["engine_versions"] == run.ENGINE_VERSIONS
        assert report["output_sha256"] == viz["output_sha256"] == row["output_sha256"]


def test_sample_plan_points_at_a_stored_run():
    sample = load("sample-plan.json")
    ids = {r["run_id"] for r in load("runs.json")}
    assert sample["run_id"] in ids and sample["context"]["budget_bdt"] > 0
    assert load(f"runs/{sample['run_id']}.json")["geometry_sha256"] == sample["geometry_sha256"]
