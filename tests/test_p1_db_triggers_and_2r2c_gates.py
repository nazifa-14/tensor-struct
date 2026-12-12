import pytest
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError

from backend.services.gates_service import evaluate_g1_to_g4_gates
from backend.services.run_store import RunStore
from engines.thermal_rc import THERMAL_RC_ENGINE_VERSION


def test_sqlite_triggers_block_raw_sql_update_and_delete(tmp_path):
    store = RunStore(f"sqlite:///{(tmp_path / 'triggers.db').as_posix()}")
    info = store.backend_info()
    assert info["dialect"] == "sqlite"
    assert "wal" in info["concurrency_mode"]

    created = store.create_run(run_kind="thermal_rc", payload={"z": 1}, result={"ok": True})

    with store.engine.begin() as conn:
        with pytest.raises(DatabaseError, match="immutable"):
            conn.execute(
                text("UPDATE simulation_runs SET status = 'tampered' WHERE run_id = :rid"),
                {"rid": created.run_id},
            )
        with pytest.raises(DatabaseError, match="append-only"):
            conn.execute(
                text("DELETE FROM simulation_runs WHERE run_id = :rid"),
                {"rid": created.run_id},
            )


def test_run_freshness_and_2r2c_gate_verification(tmp_path):
    store = RunStore(f"sqlite:///{(tmp_path / 'fresh.db').as_posix()}")
    run = store.create_run(run_kind="optimization", payload={"b": 1}, result={"ok": True})
    assert store.verify_run_freshness(run)["is_fresh"] is True

    stale_eng = run.model_copy(update={"engine_versions": {"thermal_rc": "0.0.1"}})
    assert store.verify_run_freshness(stale_eng)["stale_engine"] is True

    stale_cat = run.model_copy(update={"catalog_version": "0.0.1"})
    assert store.verify_run_freshness(stale_cat)["stale_catalog"] is True

    gates_res = evaluate_g1_to_g4_gates()
    assert gates_res["engine_version"] == THERMAL_RC_ENGINE_VERSION
    assert gates_res["rc_model_types_verified"] == ["1R1C", "2R2C"]
    assert gates_res["gates"]["G2"]["status"] == "passed"
    assert gates_res["gates"]["G3"]["status"] == "passed"
