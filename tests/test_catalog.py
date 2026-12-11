import json
import pytest
from pydantic import ValidationError

from backend.catalog import MaterialCatalog, load_material_catalog


def test_load_default_material_catalog():
    catalog = load_material_catalog()
    assert catalog.version == "1.0.0"
    assert catalog.currency == "BDT"
    assert len(catalog.entries) >= 5
    cool_roof = catalog.get_by_id("cool-roof-elastomeric-coat")
    assert cool_roof is not None
    assert cool_roof.albedo_frac > 0.7
    dhaka = cool_roof.regional_cost_per_m2["dhaka"]
    assert dhaka.min_bdt <= dhaka.likely_bdt <= dhaka.max_bdt
    assert dhaka.source and dhaka.updated_date and dhaka.price_basis


def test_catalog_rejects_duplicate_ids(tmp_path):
    catalog = load_material_catalog()
    raw = catalog.model_dump(mode="json")
    raw["entries"].append(raw["entries"][0])
    bad_file = tmp_path / "bad_catalog.json"
    bad_file.write_text(json.dumps(raw), encoding="utf-8")

    with pytest.raises(ValidationError):
        load_material_catalog(bad_file)


def test_catalog_rejects_invalid_cost_range():
    catalog = load_material_catalog()
    raw = catalog.model_dump(mode="json")
    raw["entries"][0]["regional_cost_per_m2"]["dhaka"]["min_bdt"] = 500.0
    with pytest.raises(ValidationError):
        MaterialCatalog.model_validate(raw)
