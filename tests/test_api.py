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
