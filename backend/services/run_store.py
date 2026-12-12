from dataclasses import dataclass
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Callable
import uuid

from sqlalchemy import create_engine, event, inspect, select, text
from sqlalchemy.orm import sessionmaker

from backend.catalog import load_material_catalog
from backend.db.models import SimulationRunRecord
from backend.schemas.runs import StoredRunSchema
from engines.thermal_rc import THERMAL_RC_ENGINE_VERSION

ENGINE_VERSIONS: dict[str, str] = {
    "thermal_rc": THERMAL_RC_ENGINE_VERSION,
    "optimization": "0.2.0",
    "calibration": "0.2.0",
    "surrogate": "0.2.0",
}


def _default_catalog_version() -> str:
    try:
        return load_material_catalog().version
    except Exception:
        return "1.0.0"


@event.listens_for(SimulationRunRecord, "before_update")
def _prevent_immutable_run_mutation(_mapper: Any, _connection: Any, target: SimulationRunRecord) -> None:
    hist = inspect(target).attrs.status.history
    prev_status = hist.deleted[0] if hist.deleted else target.status
    if prev_status in {"completed", "failed"}:
        raise ValueError(f"SimulationRunRecord {target.run_id} is immutable once {prev_status}")


def compute_payload_sha256(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _to_schema(rec: SimulationRunRecord) -> StoredRunSchema:
    return StoredRunSchema(
        run_id=rec.run_id,
        run_kind=rec.run_kind,
        input_sha256=rec.input_sha256,
        output_sha256=rec.output_sha256,
        weather_sha256=rec.weather_sha256,
        catalog_version=rec.catalog_version,
        engine_versions=rec.engine_versions,
        seed=rec.seed,
        is_scenario=rec.is_scenario,
        scenario_tag=rec.scenario_tag,
        status=rec.status,
        payload_json=rec.payload_json,
        result_json=rec.result_json,
        created_at=rec.created_at.isoformat() if rec.created_at else datetime.now(timezone.utc).isoformat(),
    )


class RunStore:
    """Immutable run store backed by local SQLite or configured SQLAlchemy URL."""

    def __init__(self, db_url: str | None = None) -> None:
        if db_url is None:
            default_path = Path(os.getenv("TENSORSTRUCT_RUNS_DB", "data/tensorstruct_runs.db"))
            default_path.parent.mkdir(parents=True, exist_ok=True)
            db_url = f"sqlite:///{default_path.as_posix()}"
        self.engine = create_engine(
            db_url,
            connect_args={"check_same_thread": False} if db_url.startswith("sqlite") else {},
        )
        SimulationRunRecord.__table__.create(self.engine, checkfirst=True)
        if self.engine.dialect.name == "sqlite":
            with self.engine.begin() as conn:
                conn.execute(text("PRAGMA journal_mode=WAL;"))
                conn.execute(text("PRAGMA busy_timeout=5000;"))
                conn.execute(
                    text(
                        """
                        CREATE TRIGGER IF NOT EXISTS prevent_simulation_runs_update
                        BEFORE UPDATE ON simulation_runs
                        WHEN OLD.status IN ('completed', 'failed')
                        BEGIN
                            SELECT RAISE(ABORT, 'simulation_runs record is immutable once finalized');
                        END;
                        """
                    )
                )
                conn.execute(
                    text(
                        """
                        CREATE TRIGGER IF NOT EXISTS prevent_simulation_runs_delete
                        BEFORE DELETE ON simulation_runs
                        BEGIN
                            SELECT RAISE(ABORT, 'simulation_runs is append-only; delete forbidden');
                        END;
                        """
                    )
                )
        self._session_maker = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)

    def create_run(
        self,
        *,
        run_kind: str,
        payload: dict[str, Any],
        result: dict[str, Any],
        weather_sha256: str | None = None,
        catalog_version: str | None = None,
        seed: int = 42,
        status: str = "completed",
        run_id: str | None = None,
    ) -> StoredRunSchema:
        rid = run_id or str(uuid.uuid4())
        input_sha = compute_payload_sha256(payload)
        output_sha = compute_payload_sha256(result)
        cat_ver = catalog_version or _default_catalog_version()
        with self._session_maker() as session:
            if session.get(SimulationRunRecord, rid) is not None:
                raise ValueError(f"Run {rid} already exists (immutable)")
            rec = SimulationRunRecord(
                run_id=rid,
                run_kind=run_kind,
                input_sha256=input_sha,
                output_sha256=output_sha,
                weather_sha256=weather_sha256,
                catalog_version=cat_ver,
                engine_versions=dict(ENGINE_VERSIONS),
                seed=seed,
                is_scenario=True,
                scenario_tag="scenario_not_forecast",
                status=status,
                payload_json=payload,
                result_json=result,
            )
            session.add(rec)
            session.commit()
            session.refresh(rec)
            return _to_schema(rec)

    def finalize_run(self, run_id: str, *, status: str, result: dict[str, Any]) -> StoredRunSchema:
        with self._session_maker() as session:
            rec = session.get(SimulationRunRecord, run_id)
            if rec is None:
                raise KeyError(f"Unknown run_id: {run_id}")
            if rec.status in {"completed", "failed"}:
                raise ValueError(f"Run {run_id} is immutable once {rec.status}")
            rec.status = status
            rec.result_json = result
            rec.output_sha256 = compute_payload_sha256(result)
            session.commit()
            session.refresh(rec)
            return _to_schema(rec)

    def get_run(self, run_id: str) -> StoredRunSchema | None:
        with self._session_maker() as session:
            rec = session.get(SimulationRunRecord, run_id)
            return _to_schema(rec) if rec is not None else None

    def list_runs(self, limit: int = 50) -> list[StoredRunSchema]:
        with self._session_maker() as session:
            stmt = select(SimulationRunRecord).order_by(SimulationRunRecord.created_at.desc()).limit(limit)
            return [_to_schema(r) for r in session.scalars(stmt).all()]

    @staticmethod
    def is_run_stale(run: StoredRunSchema) -> bool:
        return run.engine_versions.get("thermal_rc") != ENGINE_VERSIONS["thermal_rc"]

    @staticmethod
    def verify_run_freshness(run: StoredRunSchema) -> dict[str, Any]:
        expected_cat = _default_catalog_version()
        stale_engine = run.engine_versions.get("thermal_rc") != ENGINE_VERSIONS["thermal_rc"]
        stale_catalog = run.catalog_version != expected_cat
        return {
            "is_fresh": not (stale_engine or stale_catalog),
            "stale_engine": stale_engine,
            "stale_catalog": stale_catalog,
            "expected_thermal_rc_version": ENGINE_VERSIONS["thermal_rc"],
            "expected_catalog_version": expected_cat,
        }

    def backend_info(self) -> dict[str, str]:
        dialect = self.engine.dialect.name
        if dialect == "sqlite":
            return {
                "dialect": "sqlite",
                "concurrency_mode": "wal_busy_timeout_5000ms",
                "schema_note": "Auto-created simulation_runs table with BEFORE UPDATE/DELETE triggers; Alembic targets Postgres/PostGIS",
            }
        return {
            "dialect": dialect,
            "concurrency_mode": "server_mvcc",
            "schema_note": "Managed via Alembic migrations",
        }


@dataclass(frozen=True)
class ReRunComparison:
    original_run_id: str
    rerun_run_id: str
    identical_input_sha256: bool
    identical_output_sha256: bool
    identical_catalog_version: bool
    identical_engine_versions: bool


def rerun_and_compare(
    store: RunStore,
    original_run_id: str,
    worker_fn: Callable[[dict[str, Any], int], dict[str, Any]],
) -> ReRunComparison:
    """Re-execute a stored run's payload & seed into a new immutable record and compare hashes."""
    orig = store.get_run(original_run_id)
    if orig is None:
        raise KeyError(f"Unknown run_id: {original_run_id}")
    new_result = worker_fn(orig.payload_json, orig.seed)
    rerun = store.create_run(
        run_kind=orig.run_kind,
        payload=orig.payload_json,
        result=new_result,
        weather_sha256=orig.weather_sha256,
        catalog_version=orig.catalog_version,
        seed=orig.seed,
        status="completed",
    )
    return ReRunComparison(
        original_run_id=orig.run_id,
        rerun_run_id=rerun.run_id,
        identical_input_sha256=(orig.input_sha256 == rerun.input_sha256),
        identical_output_sha256=(orig.output_sha256 == rerun.output_sha256),
        identical_catalog_version=(orig.catalog_version == rerun.catalog_version),
        identical_engine_versions=(orig.engine_versions == rerun.engine_versions),
    )


class LocalJobQueue:
    """In-process non-durable job queue (ThreadPoolExecutor; no Docker/Redis required).

    Limitation: In-flight queued tasks are lost if the Python process exits.
    Multi-user production deployments should use a durable broker (e.g., Redis + Celery/arq).
    """

    def __init__(self, store: RunStore, max_workers: int = 2) -> None:
        self.store = store
        self.executor = ThreadPoolExecutor(max_workers=max_workers)

    @staticmethod
    def queue_info() -> dict[str, Any]:
        return {
            "backend": "in_process_thread_pool",
            "durable": False,
            "limitation": "In-flight jobs lost on process restart; use Redis/Celery for multi-user durability",
        }

    def submit(
        self,
        *,
        run_kind: str,
        payload: dict[str, Any],
        worker_fn: Callable[[dict[str, Any], int], dict[str, Any]],
        weather_sha256: str | None = None,
        seed: int = 42,
    ) -> tuple[StoredRunSchema, Future[StoredRunSchema]]:
        queued = self.store.create_run(
            run_kind=run_kind,
            payload=payload,
            result={},
            weather_sha256=weather_sha256,
            seed=seed,
            status="queued",
        )

        def _run_task() -> StoredRunSchema:
            try:
                out = worker_fn(payload, seed)
                return self.store.finalize_run(queued.run_id, status="completed", result=out)
            except Exception as exc:
                return self.store.finalize_run(
                    queued.run_id, status="failed", result={"error": str(exc)}
                )

        fut = self.executor.submit(_run_task)
        return queued, fut
