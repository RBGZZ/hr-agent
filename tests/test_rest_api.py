"""REST doors for the interview scoring agent + store reads."""
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def _mock_env(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.setenv("SKIP_INTERVIEW_SIM", "true")
    from graph.provider import reset_provider
    reset_provider()


def _client():
    from web.server import app
    return TestClient(app)


def test_mock_interview_then_score_advances_stage():
    c = _client()
    from tools.datastore import get_store
    get_store().set_stage("resume_01", "tech_interview")

    r1 = c.post("/api/candidates/resume_01/mock-interview", json={"interview_type": "tech"})
    assert r1.status_code == 200
    iid = r1.json()["interview_id"]
    assert r1.json()["record"]["transcript"]

    r2 = c.post(f"/api/interviews/{iid}/score", json={"candidate_id": "resume_01"})
    assert r2.status_code == 200
    body = r2.json()
    assert body["verdict"] in ("pass", "fail")
    assert body["report"]

    r3 = c.get("/api/candidates/resume_01/pipeline")
    assert r3.status_code == 200
    assert r3.json()["stage"] in ("hr_interview", "eliminated")   # advanced by report node
