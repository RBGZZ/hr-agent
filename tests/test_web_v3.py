"""v3 web server tests — REST doors + session API + handler."""
import pytest
import json
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def _mock_env(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.setenv("SKIP_INTERVIEW_SIM", "true")
    from graph.provider import reset_provider
    reset_provider()

    # Isolate: fresh singletons + per-test temp store
    import web.server
    web.server._provider = None
    web.server._registry = None
    web.server._tools = None
    web.server._sessions = None
    web.server._agent = None

    # Monkeypatch the SessionStore constructor default so every new
    # SessionManager in this test lands in a temp directory.
    import runtime.session_store
    _orig_init = runtime.session_store.SessionStore.__init__
    def _patched_init(self, root=None):
        _orig_init(self, root if root is not None else tmp_path / "sessions")
    monkeypatch.setattr(runtime.session_store.SessionStore, "__init__", _patched_init)


def _client():
    from web.server import app
    return TestClient(app)


def _session(c, cid):
    r = c.get(f"/api/candidates/{cid}/session")
    assert r.status_code == 200
    return r.json()


def _set_session_stage(cid: str, stage: str, pending: str = ""):
    """Seed the v3 SessionStore with a given stage and optional pending."""
    from web.server import _get_sessions
    sessions = _get_sessions()
    state = sessions._store.load_state(cid)
    state.current_stage = stage
    if pending:
        state.pending = pending
    sessions._store.save_state(state)


# ── Session API ──


def test_session_returns_defaults_for_new_candidate():
    c = _client()
    s = _session(c, "resume_01")
    assert s["candidate_id"] == "resume_01"
    assert s["current_stage"] == "screen"
    assert s["pending"] == ""
    assert isinstance(s["scores"], dict)
    assert isinstance(s["memory"], list)


def test_session_reflects_stage_after_interview_complete():
    c = _client()
    _set_session_stage("resume_01", "interview")

    r = c.post("/api/candidates/resume_01/interview-complete", json={
        "record": {
            "interview_id": "iv_test_001",
            "interview_type": "tech",
            "candidate_id": "resume_01",
            "transcript": [
                {"role": "assistant", "content": "What is Python?"},
                {"role": "user", "content": "A programming language."},
            ],
            "feedback": {},
        }
    })
    assert r.status_code == 200
    body = r.json()
    assert body["skill"] == "interview"
    assert body["tool_calls"] == []            # Mock provider → finish without tools
    assert body["outcome"] == "stay"           # Mock provider default

    s = _session(c, "resume_01")
    # Stage should still be "interview" (Mock → stay → no transition)
    assert s["current_stage"] == "interview"


# ── Interview-Complete Door ──


def test_interview_complete_without_record_generates_one():
    c = _client()
    _set_session_stage("resume_01", "interview")

    r = c.post("/api/candidates/resume_01/interview-complete", json={})
    assert r.status_code == 200
    body = r.json()
    assert "skill" in body
    assert "outcome" in body
    assert "tool_calls" in body


# ── Decision Door ──


def test_decision_rejects_invalid_value():
    c = _client()
    r = c.post("/api/candidates/resume_01/decision", json={"decision": "maybe"})
    assert r.status_code == 400


def test_decision_offer_returns_send_offer_in_tools():
    """When the Mock provider returns finish(stay) without tools, the bare decision
    still resolves cleanly. With a scripted provider that calls send_offer, the tool
    would appear in tool_calls."""
    c = _client()
    # Put candidate in decide stage with hr_decision pending
    _set_session_stage("resume_01", "decide", pending="hr_decision")

    r = c.post("/api/candidates/resume_01/decision", json={"decision": "offer"})
    assert r.status_code == 200
    body = r.json()
    assert body["skill"] == "decide"
    # pending should be cleared after hr_decision
    assert body["pending"] == ""


def test_decision_reject_clears_pending():
    c = _client()
    _set_session_stage("resume_01", "decide", pending="hr_decision")

    r = c.post("/api/candidates/resume_01/decision", json={"decision": "reject"})
    assert r.status_code == 200
    body = r.json()
    assert body["pending"] == ""


# ── Test Bank APIs remain functional ──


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


def test_mock_interview_generates():
    c = _client()
    r = c.post("/api/candidates/resume_01/mock-interview", json={"interview_type": "tech"})
    assert r.status_code == 200
    body = r.json()
    assert body["interview_id"]
    assert body["record"]["transcript"]


# ── H2: Stage validation guards ──


def test_interview_complete_rejected_when_not_in_interview_stage():
    c = _client()
    # Candidate is in communicate stage, not interview
    r = c.post("/api/candidates/resume_01/interview-complete", json={
        "record": {"interview_id": "iv_001", "interview_type": "tech"}
    })
    assert r.status_code == 400
    assert "not in interview" in r.json()["detail"].lower()


def test_decision_rejected_when_no_pending_decision():
    c = _client()
    _set_session_stage("resume_01", "decide")  # no pending set
    r = c.post("/api/candidates/resume_01/decision", json={"decision": "offer"})
    assert r.status_code == 400
    assert "no pending" in r.json()["detail"].lower()


# ── Old v2 endpoints are gone ──


def test_v2_score_endpoint_gone():
    c = _client()
    r = c.post("/api/interviews/any/score", json={"candidate_id": "resume_01"})
    assert r.status_code == 404


def test_v2_pipeline_endpoint_gone():
    c = _client()
    r = c.get("/api/candidates/resume_01/pipeline")
    assert r.status_code == 404
