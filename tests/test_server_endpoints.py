"""Server HTTP 工具端点测试 —— Task 1: POST /api/tools/{tool_name}"""
import pytest
from fastapi.testclient import TestClient

# 导入 app（需先确保 server.py 暴露 app 对象）
import sys
from pathlib import Path

src_dir = str(Path(__file__).parent.parent / "src")
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

# server.py 的 app 对象
from web.server import app

client = TestClient(app)


class FakeWebUI:
    def __init__(self, fail=False):
        self.fail = fail
        self.sent = []

    async def send_json(self, payload):
        if self.fail:
            raise RuntimeError("closed")
        self.sent.append(payload)


def test_tool_endpoint_get_resume_returns_ok_or_error():
    """GET_CANDIDATE_RESUME 端点返回 200 且 body 含 status 字段"""
    resp = client.post("/api/tools/get_candidate_resume", json={"candidate_id": "resume_01"})
    assert resp.status_code == 200
    body = resp.json()
    assert "status" in body
    assert body["status"] in ("ok", "error")


def test_tool_endpoint_nonexistent_returns_error():
    """不存在的工具返回 status=error"""
    resp = client.post("/api/tools/nonexistent_tool", json={})
    assert resp.status_code == 200
    assert resp.json()["status"] == "error"


def test_tool_endpoint_response_has_data_and_summary():
    """成功调用的响应含 data 和 summary 字段"""
    resp = client.post("/api/tools/get_candidate_resume", json={"candidate_id": "resume_01"})
    body = resp.json()
    assert "data" in body
    assert "summary" in body


def test_platform_store_persists_conversation_history():
    from tools.datastore import CandidateStore

    store = CandidateStore()
    store.append_conversation(
        "resume_01",
        role="candidate",
        content="你好，我想了解岗位",
        source="webui",
    )
    store.append_conversation(
        "resume_01",
        role="agent",
        content="你好，可以先看看你的简历吗",
        source="agent",
    )

    history = store.get_conversation("resume_01", limit=10)

    assert [m["role"] for m in history] == ["candidate", "agent"]
    assert history[0]["content"] == "你好，我想了解岗位"
    assert history[1]["source"] == "agent"
    assert "ts" in history[0]


def test_platform_store_persists_agent_snapshot_and_trace():
    from tools.datastore import CandidateStore

    store = CandidateStore()
    snapshot = {
        "stage": "screen",
        "scores": {"screen": {"score": 85}},
        "pending": "",
    }
    trace = {
        "type": "turn_done",
        "cid": "resume_01",
        "stage": "screen",
        "tool_calls": [{"name": "get_candidate_resume"}],
    }

    store.save_agent_snapshot("resume_01", snapshot)
    store.append_agent_trace("resume_01", trace)

    assert store.get_agent_snapshot("resume_01") == snapshot
    assert store.get_agent_trace("resume_01") == [trace]


def test_platform_store_marks_resume_submitted():
    from tools.datastore import CandidateStore

    store = CandidateStore()
    store.mark_resume_submitted("resume_01", resume_id="resume_01")

    submission = store.get_resume_submission("resume_01")

    assert submission["resume_id"] == "resume_01"
    assert submission["source"] == "platform"
    assert "submitted_at" in submission


def test_platform_store_conversation_limit_zero_returns_all_rows():
    from tools.datastore import CandidateStore

    store = CandidateStore()
    store.append_conversation("resume_01", role="candidate", content="first")
    store.append_conversation("resume_01", role="agent", content="second")
    store.append_conversation("resume_01", role="candidate", content="third")

    history = store.get_conversation("resume_01", limit=0)

    assert [message["content"] for message in history] == ["first", "second", "third"]


def test_platform_store_agent_trace_limit_zero_returns_all_rows():
    from tools.datastore import CandidateStore

    store = CandidateStore()
    store.append_agent_trace("resume_01", {"step": 1})
    store.append_agent_trace("resume_01", {"step": 2})
    store.append_agent_trace("resume_01", {"step": 3})

    trace = store.get_agent_trace("resume_01", limit=0)

    assert [entry["step"] for entry in trace] == [1, 2, 3]


def test_platform_store_deep_copies_snapshot_and_trace_on_save():
    from tools.datastore import CandidateStore

    store = CandidateStore()
    snapshot = {"scores": {"screen": {"score": 85}}}
    trace = {"tool_calls": [{"name": "get_candidate_resume"}]}

    store.save_agent_snapshot("resume_01", snapshot)
    store.append_agent_trace("resume_01", trace)
    snapshot["scores"]["screen"]["score"] = 0
    trace["tool_calls"][0]["name"] = "mutated"

    assert store.get_agent_snapshot("resume_01")["scores"]["screen"]["score"] == 85
    assert store.get_agent_trace("resume_01")[0]["tool_calls"][0]["name"] == "get_candidate_resume"


def test_platform_store_deep_copies_getter_returns():
    from tools.datastore import CandidateStore

    store = CandidateStore()
    store.append_conversation(
        "resume_01",
        role="candidate",
        content="hello",
        meta={"tags": ["initial"]},
    )
    store.save_agent_snapshot("resume_01", {"scores": {"screen": {"score": 85}}})
    store.append_agent_trace("resume_01", {"tool_calls": [{"name": "get_candidate_resume"}]})
    store.mark_resume_submitted("resume_01", resume_id="resume_01")

    conversation = store.get_conversation("resume_01")
    snapshot = store.get_agent_snapshot("resume_01")
    trace = store.get_agent_trace("resume_01")
    submission = store.get_resume_submission("resume_01")

    conversation[0]["meta"]["tags"].append("mutated")
    snapshot["scores"]["screen"]["score"] = 0
    trace[0]["tool_calls"][0]["name"] = "mutated"
    submission["resume_id"] = "mutated"

    assert store.get_conversation("resume_01")[0]["meta"]["tags"] == ["initial"]
    assert store.get_agent_snapshot("resume_01")["scores"]["screen"]["score"] == 85
    assert store.get_agent_trace("resume_01")[0]["tool_calls"][0]["name"] == "get_candidate_resume"
    assert store.get_resume_submission("resume_01")["resume_id"] == "resume_01"


def test_send_message_tool_persists_platform_conversation():
    from fastapi.testclient import TestClient
    from web.server import app

    client = TestClient(app)

    resp = client.post(
        "/api/tools/send_message",
        json={"candidate_id": "resume_01", "content": "你好，请发简历"},
    )
    history_resp = client.post(
        "/api/tools/get_conversation_history",
        json={"candidate_id": "resume_01", "limit": 5},
    )

    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    history = history_resp.json()["data"]["messages"]
    assert history[-1]["role"] == "agent"
    assert history[-1]["content"] == "你好，请发简历"


def test_get_conversation_history_tool_returns_candidate_messages():
    from fastapi.testclient import TestClient
    from tools.datastore import get_store
    from web.server import app

    get_store().append_conversation(
        "resume_02",
        role="candidate",
        content="我已经投递简历",
        source="webui",
    )
    client = TestClient(app)

    resp = client.post(
        "/api/tools/get_conversation_history",
        json={"candidate_id": "resume_02", "limit": 5},
    )

    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    assert resp.json()["data"]["messages"][-1]["content"] == "我已经投递简历"


def test_send_message_tool_forwards_platform_message_to_webui():
    from fastapi.testclient import TestClient
    import web.server as server
    from web.server import app

    cid = "review_forward_send_message"
    fake_webui = FakeWebUI()
    server._webui_connections[cid] = fake_webui
    client = TestClient(app)

    try:
        resp = client.post(
            "/api/tools/send_message",
            json={"candidate_id": cid, "content": "请补充简历"},
        )

        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"
        assert fake_webui.sent[-1] == {
            "type": "platform_message",
            "candidate_id": cid,
            "role": "agent",
            "content": "请补充简历",
            "meta": {},
        }
    finally:
        server._webui_connections.pop(cid, None)


def test_send_message_tool_webui_forward_failure_still_returns_ok():
    from fastapi.testclient import TestClient
    import web.server as server
    from web.server import app

    cid = "review_forward_failure"
    server._webui_connections[cid] = FakeWebUI(fail=True)
    client = TestClient(app)

    try:
        resp = client.post(
            "/api/tools/send_message",
            json={"candidate_id": cid, "content": "这条消息仍应成功"},
        )

        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"
    finally:
        server._webui_connections.pop(cid, None)


def test_send_decision_tools_persist_platform_conversation_meta():
    from fastapi.testclient import TestClient
    from web.server import app

    client = TestClient(app)

    offer_resp = client.post(
        "/api/tools/send_offer",
        json={"candidate_id": "review_offer_meta", "content": "恭喜通过"},
    )
    reject_resp = client.post(
        "/api/tools/send_rejection",
        json={"candidate_id": "review_reject_meta", "content": "暂不匹配"},
    )
    offer_history = client.post(
        "/api/tools/get_conversation_history",
        json={"candidate_id": "review_offer_meta", "limit": 1},
    )
    reject_history = client.post(
        "/api/tools/get_conversation_history",
        json={"candidate_id": "review_reject_meta", "limit": 1},
    )

    assert offer_resp.status_code == 200
    assert offer_resp.json()["status"] == "ok"
    assert reject_resp.status_code == 200
    assert reject_resp.json()["status"] == "ok"
    assert offer_history.json()["data"]["messages"][-1]["meta"]["decision"] == "offer"
    assert reject_history.json()["data"]["messages"][-1]["meta"]["decision"] == "reject"


def test_failed_tool_does_not_forward_platform_message():
    from fastapi.testclient import TestClient
    import web.server as server
    from web.server import app

    cid = "review_failed_tool_no_forward"
    fake_webui = FakeWebUI()
    server._webui_connections[cid] = fake_webui
    client = TestClient(app)

    try:
        resp = client.post(
            "/api/tools/nonexistent_tool",
            json={"candidate_id": cid, "content": "不应转发"},
        )

        assert resp.status_code == 200
        assert resp.json()["status"] == "error"
        assert fake_webui.sent == []
    finally:
        server._webui_connections.pop(cid, None)


def test_mock_interview_endpoint_relay_record_dict_without_coroutine():
    from fastapi.testclient import TestClient
    from web.server import app

    client = TestClient(app)

    with client.websocket_connect("/ws/agent") as agent_ws:
        resp = client.post(
            "/api/candidates/resume_01/mock-interview",
            json={"interview_type": "tech"},
        )
        event = agent_ws.receive_json()

    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    assert event["type"] == "interview_submitted"
    record = event["payload"]["record"]
    assert isinstance(record, dict)
    assert "coroutine" not in repr(record).lower()


def test_decision_endpoint_returns_503_when_agent_disconnected():
    from fastapi.testclient import TestClient
    import web.server as server
    from web.server import app

    server._agent_ws = None
    server._agent_outbox = None
    server._agent_loop = None
    client = TestClient(app)

    resp = client.post(
        "/api/candidates/resume_01/decision",
        json={"decision": "offer"},
    )

    assert resp.status_code == 503
    assert resp.json()["detail"] == "Agent not connected"


def test_candidate_session_returns_persistent_agent_state(monkeypatch, tmp_path):
    import web.server as server
    from runtime.session_store import SessionState, SessionStore
    from web.server import app

    session_store = SessionStore(root=tmp_path)
    state = SessionState(candidate_id="resume_persisted", current_stage="decide", pending="hr_decision")
    state.scores["interview"] = {"score": 85}
    session_store.save_state(state)
    session_store.append_memory(
        "resume_persisted",
        {"role": "candidate", "content": "你好", "stage": "screen"},
    )
    monkeypatch.setattr(server, "_session_store", lambda: session_store)

    client = TestClient(app)
    resp = client.get("/api/candidates/resume_persisted/session")

    assert resp.status_code == 200
    persistent = resp.json()["persistent_session"]
    assert persistent["current_stage"] == "decide"
    assert persistent["pending"] == "hr_decision"
    assert persistent["scores"]["interview"]["score"] == 85
    assert persistent["memory_count"] == 1
    assert persistent["has_history"] is True


def test_reset_candidate_session_clears_persistent_and_platform_state(monkeypatch, tmp_path):
    import web.server as server
    from runtime.session_store import SessionState, SessionStore
    from tools.datastore import get_store
    from web.server import app

    cid = "resume_reset_endpoint"
    session_store = SessionStore(root=tmp_path)
    state = SessionState(candidate_id=cid, current_stage="decide", pending="hr_decision")
    session_store.save_state(state)
    session_store.append_memory(cid, {"role": "candidate", "content": "你好", "stage": "screen"})
    monkeypatch.setattr(server, "_session_store", lambda: session_store)

    platform_store = get_store()
    platform_store.append_conversation(cid, role="candidate", content="你好")
    platform_store.save_agent_snapshot(cid, {"stage": "decide", "pending": "hr_decision"})
    platform_store.append_agent_trace(cid, {"type": "turn_done", "stage": "decide"})

    client = TestClient(app)
    resp = client.post(f"/api/candidates/{cid}/session/reset")

    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "candidate_id": cid}
    assert not (tmp_path / cid).exists()
    assert platform_store.get_conversation(cid, limit=0) == []
    assert platform_store.get_agent_snapshot(cid) == {}
    assert platform_store.get_agent_trace(cid, limit=0) == []
