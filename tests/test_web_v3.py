"""Web server REST tests for the external-Agent platform contract."""
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def _mock_env(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.setenv("SKIP_INTERVIEW_SIM", "true")
    from graph.provider import reset_provider
    reset_provider()

    import web.server
    web.server._agent_ws = None
    web.server._agent_outbox = None
    web.server._agent_loop = None

    import runtime.session_store
    original_init = runtime.session_store.SessionStore.__init__

    def patched_init(self, root=None):
        original_init(self, root if root is not None else tmp_path / "sessions")

    monkeypatch.setattr(runtime.session_store.SessionStore, "__init__", patched_init)


def _client():
    from web.server import app
    return TestClient(app)


@pytest.mark.skip(reason="Session API removed - session state is now Agent-side")
def test_session_returns_defaults_for_new_candidate():
    c = _client()
    r = c.get("/api/candidates/resume_01/session")
    assert r.status_code == 200


@pytest.mark.skip(reason="Session API removed - session state is now Agent-side")
def test_session_reflects_stage_after_interview_complete():
    c = _client()
    r = c.get("/api/candidates/resume_01/session")
    assert r.status_code == 200


def test_interview_complete_relays_to_agent():
    c = _client()

    with c.websocket_connect("/ws/agent") as agent_ws:
        r = c.post("/api/candidates/resume_01/interview-complete", json={})
        event = agent_ws.receive_json()

    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert event["type"] == "interview_submitted"
    assert event["cid"] == "resume_01"


def test_decision_rejects_invalid_value():
    c = _client()
    r = c.post("/api/candidates/resume_01/decision", json={"decision": "maybe"})
    assert r.status_code == 400


def test_decision_offer_relayed_to_agent():
    c = _client()

    with c.websocket_connect("/ws/agent") as agent_ws:
        r = c.post("/api/candidates/resume_01/decision", json={"decision": "offer"})
        event = agent_ws.receive_json()

    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert event == {
        "type": "hr_decision",
        "cid": "resume_01",
        "payload": {"decision": "offer"},
    }


def test_decision_reject_relayed_to_agent():
    c = _client()

    with c.websocket_connect("/ws/agent") as agent_ws:
        r = c.post("/api/candidates/resume_01/decision", json={"decision": "reject"})
        event = agent_ws.receive_json()

    assert r.status_code == 200
    assert event["type"] == "hr_decision"
    assert event["payload"]["decision"] == "reject"


def test_list_candidates():
    c = _client()
    r = c.get("/api/candidates")
    assert r.status_code == 200
    candidates = r.json()
    assert len(candidates) == 16
    assert candidates[0]["id"]


def test_get_candidate_detail():
    c = _client()
    r = c.get("/api/candidates/resume_01")
    assert r.status_code == 200
    body = r.json()
    assert body["info"]["name"]
    assert "resume" in body


def test_list_jds():
    c = _client()
    r = c.get("/api/jds")
    assert r.status_code == 200
    jds = r.json()
    assert len(jds) == 16
    assert jds[0]["id"]


def test_get_jd_detail():
    c = _client()
    r = c.get("/api/jds/jd_01")
    assert r.status_code == 200
    body = r.json()
    assert body["title"]


def test_mock_interview_relayed_to_agent():
    c = _client()

    with c.websocket_connect("/ws/agent") as agent_ws:
        r = c.post("/api/candidates/resume_01/mock-interview", json={"interview_type": "tech"})
        event = agent_ws.receive_json()

    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert event["type"] == "interview_submitted"
    assert event["payload"]["record"]["transcript"]


def test_mock_interview_returns_503_when_agent_disconnected():
    c = _client()
    r = c.post("/api/candidates/resume_01/mock-interview", json={"interview_type": "tech"})
    assert r.status_code == 503
    assert "agent not connected" in r.json()["detail"].lower()


def test_interview_complete_returns_503_when_agent_disconnected():
    c = _client()
    r = c.post("/api/candidates/resume_01/interview-complete", json={
        "record": {"interview_id": "iv_001", "interview_type": "tech"}
    })
    assert r.status_code == 503
    assert "agent not connected" in r.json()["detail"].lower()


def test_decision_returns_503_when_agent_disconnected():
    c = _client()
    r = c.post("/api/candidates/resume_01/decision", json={"decision": "offer"})
    assert r.status_code == 503
    assert "agent not connected" in r.json()["detail"].lower()


def test_v2_score_endpoint_gone():
    c = _client()
    r = c.post("/api/interviews/any/score", json={"candidate_id": "resume_01"})
    assert r.status_code == 404


def test_v2_pipeline_endpoint_gone():
    c = _client()
    r = c.get("/api/candidates/resume_01/pipeline")
    assert r.status_code == 404
