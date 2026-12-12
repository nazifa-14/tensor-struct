import pytest

from backend.db.models import SimulationRunRecord
from backend.services.run_store import RunStore, rerun_and_compare


def _deterministic_worker(payload: dict, seed: int) -> dict:
    return {"peak_indoor_degc": 30.0 + (seed % 5) * 0.1, "zone": payload.get("zone")}


def test_run_store_persists_hashes_catalog_version_and_reopens_db(tmp_path):
    db_url = f"sqlite:///{(tmp_path / 'persisted.db').as_posix()}"
    store1 = RunStore(db_url)
    payload = {"zone": "dhaka-1", "budget_bdt": 50000}
    result = _deterministic_worker(payload, 42)
    created = store1.create_run(
        run_kind="thermal_rc",
        payload=payload,
        result=result,
        seed=42,
    )
    assert len(created.input_sha256) == 64
    assert len(created.output_sha256) == 64
    assert created.catalog_version == "1.0.0"

    # Re-open from disk to prove real DB persistence
    store2 = RunStore(db_url)
    loaded = store2.get_run(created.run_id)
    assert loaded is not None
    assert loaded.output_sha256 == created.output_sha256
    assert loaded.catalog_version == "1.0.0"


def test_run_store_enforces_immutability(tmp_path):
    store = RunStore(f"sqlite:///{(tmp_path / 'immutable.db').as_posix()}")
    created = store.create_run(
        run_kind="thermal_rc",
        payload={"z": 1},
        result={"ok": True},
        run_id="run-fixed-1",
    )
    with pytest.raises(ValueError, match="already exists"):
        store.create_run(
            run_kind="thermal_rc",
            payload={"z": 1},
            result={"ok": True},
            run_id="run-fixed-1",
        )
    with pytest.raises(ValueError, match="immutable"):
        store.finalize_run(created.run_id, status="completed", result={"ok": False})

    # ORM-level before_update guard also blocks mutation of completed records
    with store._session_maker() as session:
        rec = session.get(SimulationRunRecord, created.run_id)
        assert rec is not None
        rec.result_json = {"tampered": True}
        with pytest.raises(ValueError, match="immutable"):
            session.commit()


def test_rerun_and_compare_determinism(tmp_path):
    store = RunStore(f"sqlite:///{(tmp_path / 'rerun.db').as_posix()}")
    payload = {"zone": "dhaka-apt"}
    orig = store.create_run(
        run_kind="thermal_rc",
        payload=payload,
        result=_deterministic_worker(payload, 77),
        seed=77,
    )
    cmp_res = rerun_and_compare(store, orig.run_id, _deterministic_worker)
    assert cmp_res.rerun_run_id != orig.run_id
    assert cmp_res.identical_input_sha256 is True
    assert cmp_res.identical_output_sha256 is True
    assert cmp_res.identical_catalog_version is True
    assert cmp_res.identical_engine_versions is True
