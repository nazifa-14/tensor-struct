from pathlib import Path

from backend.app import main as app_main
from backend.catalog import load_material_catalog
from backend.services.gates_service import evaluate_g1_to_g4_gates
from engines.climate import WeatherCache

ROOT = Path(__file__).resolve().parents[1]


def test_catalog_provenance_source_and_dates():
    cat = load_material_catalog()
    assert cat.version == "1.0.0"
    assert cat.updated_date is not None
    for entry in cat.entries:
        assert entry.source
        assert entry.updated_date is not None
        assert entry.base_cost_per_m2.source
        assert entry.base_cost_per_m2.price_basis
        assert 0.0 <= entry.confidence_score <= 1.0


def test_dhaka_weather_cache_provenance_and_license(tmp_path):
    cache = WeatherCache(tmp_path / "wcache")
    ds = cache.put_epw_file(
        "dhaka_test",
        ROOT / "data" / "samples" / "dhaka_sample.epw",
        source="bmd_tmyx_demo_slice",
        period="2025",
        license="CC-BY-4.0",
    )
    assert ds.provenance.source == "bmd_tmyx_demo_slice"
    assert ds.provenance.license == "CC-BY-4.0"
    assert len(ds.provenance.weather_sha256) == 64
    assert ds.provenance.retrieved_at is not None


def test_lockfile_cors_and_g1_partial_without_energyplus():
    lock_path = ROOT / "backend" / "requirements.lock"
    assert lock_path.exists()
    lines = [ln.strip() for ln in lock_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert any(ln.startswith("fastapi==") for ln in lines)
    assert any(ln.startswith("pydantic==") for ln in lines)

    assert "*" not in app_main._cors_origins
    gates = evaluate_g1_to_g4_gates()["gates"]
    assert gates["G1"]["status"] == "partial"
