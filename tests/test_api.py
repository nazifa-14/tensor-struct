import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("TENSOR_DATA_DIR", str(tmp_path))
    import backend.app.main as main
    importlib.reload(main)
    return TestClient(main.app)


def test_health(client):
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/health").status_code == 200


def test_create_read_list_run(client):
    r = client.post("/api/v1/runs", json={"name": "api test", "days": 3, "mc_samples": 2})
    assert r.status_code == 201
    run_id = r.json()["run_id"]
    assert client.get(f"/api/v1/runs/{run_id}").json()["output_sha256"] == r.json()["output_sha256"]
    assert client.get(f"/api/v1/runs/{run_id}/viz").json()["run_id"] == run_id
    rows = client.get("/api/v1/runs").json()
    assert [row["run_id"] for row in rows] == [run_id]
    # same input again: stored run is kept, not overwritten
    again = client.post("/api/v1/runs", json={"name": "api test", "days": 3, "mc_samples": 2})
    assert again.json()["created_at"] == r.json()["created_at"]


def test_invalid_input_and_ids(client):
    assert client.post("/api/v1/runs", json={"floors": 99}).status_code == 422
    assert client.post("/api/v1/runs", json=[1, 2]).status_code == 422
    assert client.get("/api/v1/runs/..%2F..%2Fsecret").status_code == 404
    assert client.get("/api/v1/runs/abcdefabcdef").status_code == 404


def test_gates_endpoint(client):
    body = client.get("/api/v1/gates").json()
    assert [g["id"] for g in body["gates"]] == ["G1", "G2", "G3", "G4"]
    assert body["snapshot"]["source"] == "live"


def test_report_alias(client):
    run_id = client.post("/api/v1/runs", json={"name": "r", "days": 3, "mc_samples": 2}).json()["run_id"]
    assert client.get(f"/api/v1/runs/{run_id}/report").json()["run_id"] == run_id


def test_confirm_geometry_gate(client):
    from tests.test_geometry import L_PLAN
    assert client.post("/api/v1/buildings/confirm-geometry", json={"outline": []}).status_code == 422
    c = client.post("/api/v1/buildings/confirm-geometry", json=L_PLAN).json()
    assert c["confirmed"] and c["engine_fields"]["width_m"] == 12
    unconfirmed = client.post("/api/v1/runs", json={"geometry": L_PLAN, "days": 3, "mc_samples": 2})
    assert unconfirmed.status_code == 422 and "not confirmed" in unconfirmed.json()["detail"]
    ok = client.post("/api/v1/runs", json={"geometry": L_PLAN, "geometry_confirmed_sha256": c["geometry_sha256"],
                                           "days": 3, "mc_samples": 2})
    assert ok.status_code == 201 and ok.json()["geometry_sha256"] == c["geometry_sha256"]


def test_upload_validation(client):
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 100
    r = client.post("/api/v1/uploads/validate", content=png, headers={"content-type": "image/png"})
    assert r.status_code == 200 and r.json()["content_type"] == "image/png"
    assert client.post("/api/v1/uploads/validate", content=b"MZ evil", headers={"content-type": "image/png"}).status_code == 415
    assert client.post("/api/v1/uploads/validate", content=png, headers={"content-type": "application/pdf"}).status_code == 415
    assert client.post("/api/v1/uploads/validate", content=b"", headers={"content-type": "image/png"}).status_code == 422


def test_jobs_report_progress_and_store_run(client):
    import time
    job = client.post("/api/v1/jobs", json={"name": "job test", "days": 3, "mc_samples": 2}).json()
    assert job["status"] in ("queued", "running")
    for _ in range(200):
        state = client.get(f"/api/v1/jobs/{job['job_id']}").json()
        if state["status"] in ("done", "failed"):
            break
        time.sleep(0.05)
    assert state["status"] == "done", state
    assert client.get(f"/api/v1/runs/{state['run_id']}").status_code == 200
    assert client.post("/api/v1/jobs", json={"floors": 99}).status_code == 422
    assert client.get("/api/v1/jobs/nope").status_code == 404


def test_assistant_and_climate(client):
    run_id = client.post("/api/v1/runs", json={"name": "a", "days": 3, "mc_samples": 2}).json()["run_id"]
    a = client.post(f"/api/v1/runs/{run_id}/assistant", json={"question": "Where does the heat come from?"}).json()
    assert a["validated"] and a["intent"] == "heat_sources" and a["run_id"] == run_id
    assert client.post(f"/api/v1/runs/{run_id}/assistant", json={"question": ""}).status_code == 422
    assert len(client.get(f"/api/v1/runs/{run_id}/assistant").json()["answers"]) == 7
    c = client.get("/api/v1/climate", params={"scenario": "heatwave_stress_test"}).json()
    assert c["summary"]["heatwave_days"] and len(c["daily"]["t_max"]) == c["summary"]["days"]
    assert client.get("/api/v1/climate", params={"scenario": "ice_age"}).status_code == 422
