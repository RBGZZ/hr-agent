"""WebSocket relay tests for platform, Agent client, and WebUI."""
import asyncio
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

src_dir = str(Path(__file__).parent.parent / "src")
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)


async def _run_ws(fn):
    return await asyncio.to_thread(fn)


@pytest.mark.asyncio
async def test_ws_agent_endpoint_accepts_connection():
    from web.server import app

    client = TestClient(app)

    def agent_side():
        with client.websocket_connect("/ws/agent") as ws:
            assert ws is not None
            ws.send_json({"type": "ping"})

    await _run_ws(agent_side)


@pytest.mark.asyncio
async def test_candidate_msg_relayed_to_agent():
    from web.server import app

    client = TestClient(app)

    def agent_side():
        with client.websocket_connect("/ws/agent") as agent_ws:
            data = agent_ws.receive_json()
            assert data["type"] == "candidate_msg"
            assert data["cid"] == "resume_01"
            assert "你好" in data["payload"]["text"]

    def webui_side():
        with client.websocket_connect("/ws/chat/resume_01") as webui_ws:
            webui_ws.send_json({"type": "hr_input", "content": "你好，我是测试"})
            echo = webui_ws.receive_json()
            assert echo["type"] == "hr_echo"

    agent_task = asyncio.create_task(_run_ws(agent_side))
    await asyncio.sleep(0.2)
    await _run_ws(webui_side)
    await agent_task


@pytest.mark.asyncio
async def test_send_resume_relayed_as_resume_available():
    from web.server import app

    client = TestClient(app)

    def agent_side():
        with client.websocket_connect("/ws/agent") as agent_ws:
            data = agent_ws.receive_json()
            assert data["type"] == "resume_available"
            assert data["cid"] == "resume_01"
            assert data["payload"]["resume_id"] == "resume_01"
            assert data["payload"]["source"] == "platform"

    def webui_side():
        with client.websocket_connect("/ws/chat/resume_01") as webui_ws:
            webui_ws.send_json({"type": "send_resume"})
            ack = webui_ws.receive_json()
            assert ack["type"] == "resume_submitted"
            assert "�" not in str(ack)

    agent_task = asyncio.create_task(_run_ws(agent_side))
    await asyncio.sleep(0.2)
    await _run_ws(webui_side)
    await agent_task


@pytest.mark.asyncio
async def test_turn_done_relayed_to_webui_and_saved_as_trace():
    from tools.datastore import get_store
    from web.server import app

    client = TestClient(app)

    turn = {
        "type": "turn_done",
        "cid": "resume_02",
        "reply": "匹配度 85 分",
        "stage": "screen",
        "outcome": "pass",
        "scores": {"screen": {"score": 85}},
        "pending": "",
        "tool_calls": [{"name": "get_candidate_resume"}],
        "state_snapshot": {"candidate_name": "候选人", "has_resume": True},
    }

    def webui_side():
        with client.websocket_connect("/ws/chat/resume_02") as webui_ws:
            data = webui_ws.receive_json()
            assert data["type"] == "turn_done"
            assert data["reply"] == "匹配度 85 分"
            assert data["stage"] == "screen"
            assert "tool_calls" in data
            assert "scores" in data
            assert "state_snapshot" in data

    def agent_side():
        with client.websocket_connect("/ws/agent") as agent_ws:
            agent_ws.send_json(turn)
            time.sleep(0.2)

    webui_task = asyncio.create_task(_run_ws(webui_side))
    await asyncio.sleep(0.2)
    await _run_ws(agent_side)
    await webui_task

    assert get_store().get_agent_snapshot("resume_02")["stage"] == "screen"
    assert get_store().get_agent_trace("resume_02")[-1]["type"] == "turn_done"


@pytest.mark.asyncio
async def test_turn_error_relayed_to_webui():
    from tools.datastore import get_store
    from web.server import app

    client = TestClient(app)

    def webui_side():
        with client.websocket_connect("/ws/chat/resume_04") as webui_ws:
            data = webui_ws.receive_json()
            assert data["type"] == "turn_error"
            assert data["cid"] == "resume_04"
            assert "error" in data

    def agent_side():
        with client.websocket_connect("/ws/agent") as agent_ws:
            agent_ws.send_json({
                "type": "turn_error",
                "cid": "resume_04",
                "error": "boom",
                "stage": "screen",
            })
            time.sleep(0.2)

    webui_task = asyncio.create_task(_run_ws(webui_side))
    await asyncio.sleep(0.2)
    await _run_ws(agent_side)
    await webui_task

    assert get_store().get_agent_trace("resume_04")[-1]["type"] == "turn_error"


@pytest.mark.asyncio
async def test_turn_start_relayed_to_webui_and_saved_as_trace():
    from tools.datastore import get_store
    from web.server import app

    client = TestClient(app)

    def webui_side():
        with client.websocket_connect("/ws/chat/resume_05") as webui_ws:
            data = webui_ws.receive_json()
            assert data["type"] == "turn_start"
            assert data["cid"] == "resume_05"

    def agent_side():
        with client.websocket_connect("/ws/agent") as agent_ws:
            agent_ws.send_json({
                "type": "turn_start",
                "cid": "resume_05",
                "stage": "screen",
                "event_type": "candidate_msg",
            })
            time.sleep(0.2)

    webui_task = asyncio.create_task(_run_ws(webui_side))
    await asyncio.sleep(0.2)
    await _run_ws(agent_side)
    await webui_task

    assert get_store().get_agent_trace("resume_05")[-1]["type"] == "turn_start"


@pytest.mark.asyncio
async def test_resume_signal_then_agent_fetches_resume_tool_endpoint():
    from web.server import app

    client = TestClient(app)

    with client.websocket_connect("/ws/agent") as agent_ws:
        with client.websocket_connect("/ws/chat/resume_01") as webui_ws:
            webui_ws.send_json({"type": "send_resume"})
            ack = webui_ws.receive_json()
            event = agent_ws.receive_json()

            assert ack["type"] == "resume_submitted"
            assert event["type"] == "resume_available"

            resp = client.post(
                "/api/tools/get_candidate_resume",
                json={"candidate_id": event["cid"]},
            )

            assert resp.status_code == 200
            assert resp.json()["status"] == "ok"
            assert "resume_text" in resp.json()["data"]


@pytest.mark.asyncio
async def test_send_resume_does_not_send_candidate_msg_to_agent():
    from web.server import app

    client = TestClient(app)

    with client.websocket_connect("/ws/agent") as agent_ws:
        with client.websocket_connect("/ws/chat/resume_01") as webui_ws:
            webui_ws.send_json({"type": "send_resume"})
            webui_ws.receive_json()
            event = agent_ws.receive_json()

            assert event["type"] == "resume_available"
            assert event["payload"] == {"resume_id": "resume_01", "source": "platform"}


@pytest.mark.asyncio
async def test_chat_ws_simulate_interview_relayed_to_agent(monkeypatch):
    import web.server as server
    from web.server import app

    client = TestClient(app)
    relayed = []

    class Record:
        def to_dict(self):
            return {"candidate_id": "resume_01", "interview_id": "mock_01"}

    async def fake_generate_mock_interview(cid, interview_type):
        assert cid == "resume_01"
        assert interview_type == "tech"
        return Record()

    async def fake_relay(cid, event):
        relayed.append((cid, event))
        return True

    monkeypatch.setattr(server, "generate_mock_interview", fake_generate_mock_interview)
    monkeypatch.setattr(server, "_relay_to_agent", fake_relay)

    with client.websocket_connect("/ws/chat/resume_01") as webui_ws:
        webui_ws.send_json({"type": "simulate_interview", "cid": "resume_01"})
        await asyncio.sleep(0.1)

    assert relayed == [
        (
            "resume_01",
            {
                "type": "interview_submitted",
                "cid": "resume_01",
                "payload": {"record": {"candidate_id": "resume_01", "interview_id": "mock_01"}},
            },
        )
    ]


@pytest.mark.asyncio
async def test_chat_ws_hr_decision_relayed_to_agent(monkeypatch):
    import web.server as server
    from web.server import app

    client = TestClient(app)
    relayed = []

    async def fake_relay(cid, event):
        relayed.append((cid, event))
        return True

    monkeypatch.setattr(server, "_relay_to_agent", fake_relay)

    with client.websocket_connect("/ws/chat/resume_01") as webui_ws:
        webui_ws.send_json({"type": "hr_decision", "decision": "offer", "cid": "resume_01"})
        await asyncio.sleep(0.1)

    assert relayed == [
        (
            "resume_01",
            {
                "type": "hr_decision",
                "cid": "resume_01",
                "payload": {"decision": "offer"},
            },
        )
    ]


@pytest.mark.asyncio
async def test_agent_log_relayed_to_webui_and_saved_as_trace():
    from tools.datastore import get_store
    from web.server import app

    client = TestClient(app)
    event = {
        "type": "agent_log",
        "cid": "resume_08",
        "entry": {
            "kind": "tool_call",
            "label": "Call tool get_candidate_resume",
            "payload": {
                "name": "get_candidate_resume",
                "arguments": {"candidate_id": "resume_08"},
            },
        },
    }

    def webui_side():
        with client.websocket_connect("/ws/chat/resume_08") as webui_ws:
            data = webui_ws.receive_json()
            assert data["type"] == "agent_log"
            assert data["entry"]["kind"] == "tool_call"

    def agent_side():
        with client.websocket_connect("/ws/agent") as agent_ws:
            agent_ws.send_json(event)
            time.sleep(0.2)

    webui_task = asyncio.create_task(_run_ws(webui_side))
    await asyncio.sleep(0.2)
    await _run_ws(agent_side)
    await webui_task

    assert get_store().get_agent_trace("resume_08")[-1]["type"] == "agent_log"


@pytest.mark.asyncio
async def test_turn_done_does_not_relay_work_log_to_webui():
    from web.server import app

    client = TestClient(app)
    turn = {
        "type": "turn_done",
        "cid": "resume_09",
        "reply": "收到",
        "stage": "screen",
        "outcome": "stay",
        "scores": {},
        "pending": "",
        "tool_calls": [],
        "state_snapshot": {},
        "work_log": [
            {
                "kind": "stage_select",
                "label": "Selected skill",
                "payload": {"stage": "screen"},
            },
            {
                "kind": "finish",
                "label": "Finish turn",
                "payload": {"outcome": "stay"},
            },
        ],
    }

    def webui_side():
        with client.websocket_connect("/ws/chat/resume_09") as webui_ws:
            data = webui_ws.receive_json()
            assert data["type"] == "turn_done"
            assert "work_log" not in data

    def agent_side():
        with client.websocket_connect("/ws/agent") as agent_ws:
            agent_ws.send_json(turn)
            time.sleep(0.2)

    webui_task = asyncio.create_task(_run_ws(webui_side))
    await asyncio.sleep(0.2)
    await _run_ws(agent_side)
    await webui_task


def test_agent_client_event_preview_caps_payload_and_adds_log_ts():
    from agent_client.main import _preview_payload, _agent_log_event

    payload = {"text": "x" * 1300}
    preview = _preview_payload(payload, limit=100)
    event = _agent_log_event("resume_10", "event_received", "Received platform event", preview)

    assert preview["size"] > 100
    assert preview["truncated"] is True
    assert len(preview["preview"]) == 100
    assert event["entry"]["ts"]
    assert event["entry"]["payload"]["preview"]


def test_agent_client_turn_done_previews_large_tool_call_arguments():
    from agent_client.main import _preview_tool_calls

    tool_calls = [
        {
            "name": "send_message",
            "arguments": {"content": "x" * 1300},
            "result_status": "ok",
        }
    ]

    previewed = _preview_tool_calls(tool_calls, limit=100)

    assert previewed[0]["name"] == "send_message"
    assert previewed[0]["result_status"] == "ok"
    assert previewed[0]["arguments"]["truncated"] is True
    assert len(previewed[0]["arguments"]["preview"]) == 100
    assert tool_calls[0]["arguments"] == {"content": "x" * 1300}


@pytest.mark.asyncio
async def test_candidate_msg_relay_includes_bound_jd_id():
    from web.server import app

    client = TestClient(app)

    def agent_side():
        with client.websocket_connect("/ws/agent") as agent_ws:
            data = agent_ws.receive_json()
            assert data["type"] == "candidate_msg"
            assert data["cid"] == "resume_01"
            assert data["payload"]["text"] == "我想了解这个岗位"
            assert data["payload"]["jd_id"] == "jd_01"

    def webui_side():
        with client.websocket_connect("/ws/chat/resume_01") as webui_ws:
            webui_ws.send_json({"type": "hr_input", "content": "我想了解这个岗位"})
            echo = webui_ws.receive_json()
            assert echo["type"] == "hr_echo"

    agent_task = asyncio.create_task(_run_ws(agent_side))
    await asyncio.sleep(0.2)
    await _run_ws(webui_side)
    await agent_task


@pytest.mark.asyncio
async def test_candidate_msg_relay_accepts_matching_client_jd_id():
    from web.server import app

    client = TestClient(app)

    def agent_side():
        with client.websocket_connect("/ws/agent") as agent_ws:
            data = agent_ws.receive_json()
            assert data["payload"]["jd_id"] == "jd_01"

    def webui_side():
        with client.websocket_connect("/ws/chat/resume_01") as webui_ws:
            webui_ws.send_json({"type": "hr_input", "content": "你好", "jd_id": "jd_01"})
            assert webui_ws.receive_json()["type"] == "hr_echo"

    agent_task = asyncio.create_task(_run_ws(agent_side))
    await asyncio.sleep(0.2)
    await _run_ws(webui_side)
    await agent_task


@pytest.mark.asyncio
async def test_candidate_msg_relay_rejects_mismatched_client_jd_id(monkeypatch):
    import web.server as server
    from web.server import app

    relayed = []

    async def fake_relay(cid, event):
        relayed.append((cid, event))
        return True

    monkeypatch.setattr(server, "_relay_to_agent", fake_relay)

    client = TestClient(app)
    with client.websocket_connect("/ws/chat/resume_01") as webui_ws:
        webui_ws.send_json({"type": "hr_input", "content": "你好", "jd_id": "jd_02"})
        error = webui_ws.receive_json()

    assert error["type"] == "error"
    assert "jd_id" in error["message"]
    assert relayed == []
