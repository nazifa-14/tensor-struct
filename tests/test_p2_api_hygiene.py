from fastapi import HTTPException
import pytest

from backend.app import main as app_main
from backend.services.run_store import LocalJobQueue, RunStore


def test_upload_validation_size_and_extension():
    ok = app_main.validate_upload_metadata(
        app_main.UploadValidationRequest(filename="dhaka.epw", content_bytes_len=4096)
    )
    assert ok["ok"] is True
    assert ok["extension"] == ".epw"

    with pytest.raises(HTTPException) as bad_ext:
        app_main.validate_upload_metadata(
            app_main.UploadValidationRequest(filename="malware.exe", content_bytes_len=100)
        )
    assert bad_ext.value.status_code == 415

    with pytest.raises(HTTPException) as too_big:
        app_main.validate_upload_metadata(
            app_main.UploadValidationRequest(filename="huge.csv", content_bytes_len=2_000_000)
        )
    assert too_big.value.status_code == 413


def test_in_memory_rate_limiter_and_non_durable_queue(tmp_path):
    limiter = app_main.InMemoryRateLimiter(max_requests=2, window_seconds=60.0)
    limiter.check("client-1")
    limiter.check("client-1")
    with pytest.raises(HTTPException) as limited:
        limiter.check("client-1")
    assert limited.value.status_code == 429

    store = RunStore(f"sqlite:///{(tmp_path / 'q.db').as_posix()}")
    q = LocalJobQueue(store)
    info = q.queue_info()
    assert info["durable"] is False
    assert "lost on process restart" in info["limitation"]
