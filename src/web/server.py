"""FastAPI WebSocket + REST 服务 — v3 单 Agent 技能运行时."""
import asyncio
import contextlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from config.loader import load_settings
from config.logging_setup import get_logger, setup_logging
from runtime.session_store import DEFAULT_STAGE, SessionStore
from tools import get_tool_registry
from tools.datastore import get_store
from tools.interview_source import generate_mock_interview

STATIC_DIR = Path(__file__).parent / "static"

_settings = load_settings()
setup_logging(_settings)

logger = get_logger("web")

app = FastAPI(title="BOSS直聘 Agent Web Chat — v3")

_tools = None
_agent_ws = None
_agent_outbox: asyncio.Queue | None = None
_agent_loop: asyncio.AbstractEventLoop | None = None
_webui_connections: dict[str, Any] = {}


@dataclass
class ClientState:
    ws: WebSocket
    outbox: asyncio.Queue
    loop: asyncio.AbstractEventLoop


_webui_clients: dict[str, ClientState] = {}


def _get_tools():
    global _tools
    if _tools is None:
        _tools = get_tool_registry()
    return _tools


def _session_store() -> SessionStore:
    return SessionStore()


def _persistent_session_view(cid: str) -> dict:
    state = _session_store().load_state(cid)
    has_history = bool(
        state.conversation
        or state.scores
        or state.records
        or state.resume
        or state.pending
        or state.current_stage != DEFAULT_STAGE
    )
    return {
        "current_stage": state.current_stage,
        "pending": state.pending,
        "scores": state.scores,
        "memory_count": len(state.conversation),
        "has_history": has_history,
    }


async def _relay_to_agent(cid: str, event: dict) -> bool:
    if _agent_outbox is None or _agent_loop is None:
        return False
    if asyncio.get_running_loop() is _agent_loop:
        _agent_outbox.put_nowait(event)
    else:
        _agent_loop.call_soon_threadsafe(_agent_outbox.put_nowait, event)
    return True


async def _send_to_webui(cid: str, event: dict) -> bool:
    client = _webui_clients.get(cid)
    if client is not None:
        if asyncio.get_running_loop() is client.loop:
            client.outbox.put_nowait(event)
        else:
            client.loop.call_soon_threadsafe(client.outbox.put_nowait, event)
        return True

    connection = _webui_connections.get(cid)
    if connection is not None:
        await connection.send_json(event)
        return True

    return False


async def _forward_platform_message(tool_name: str, result) -> None:
    if tool_name not in {"send_message", "send_offer", "send_rejection"}:
        return
    if getattr(result, "status", "") != "ok":
        return

    try:
        data = getattr(result, "data", {}) or {}
        message = data.get("message") or {}
        cid = data.get("candidate_id", "")
        content = message.get("content", "")
        if not content:
            return

        await _send_to_webui(cid, {
            "type": "platform_message",
            "candidate_id": cid,
            "role": "agent",
            "content": content,
            "meta": message.get("meta", {}),
        })
    except Exception:
        logger.warning(
            "webui_forward_failed",
            extra={"tool_name": tool_name},
            exc_info=True,
        )


@app.post("/api/tools/{tool_name}")
async def tool_endpoint(tool_name: str, request: Request):
    """Agent HTTP REST tool endpoint."""
    tools = _get_tools()
    try:
        body = await request.json()
        result = await tools.execute(tool_name, **body)
        await _forward_platform_message(tool_name, result)
        data = result.data if hasattr(result, "data") else {"value": str(result)}
        return {
            "status": result.status,
            "data": data,
            "summary": getattr(result, "summary", ""),
            "duration_ms": getattr(result, "duration_ms", 0),
        }
    except KeyError:
        return {
            "status": "error",
            "data": {"error": f"Tool not found: {tool_name}"},
            "summary": "",
        }
    except Exception as exc:
        return {"status": "error", "data": {"error": str(exc)}, "summary": ""}


@app.get("/")
async def root():
    return FileResponse(
        STATIC_DIR / "index.html",
        media_type="text/html; charset=utf-8",
        headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
    )


@app.get("/api/candidates")
async def list_candidates():
    return get_store().list_candidates()


@app.get("/api/candidates/{cid}")
async def get_candidate_detail(cid: str):
    store = get_store()
    resume = store.get_resume(cid)
    info = store.get_candidate(cid)
    return {"info": info, "resume": resume}


@app.get("/api/candidates/{cid}/session")
async def get_candidate_session(cid: str):
    store = get_store()
    return {
        "candidate_id": cid,
        "snapshot": store.get_agent_snapshot(cid),
        "persistent_session": _persistent_session_view(cid),
        "conversation": store.get_conversation(cid, limit=100),
        "trace": store.get_agent_trace(cid, limit=100),
    }


@app.post("/api/candidates/{cid}/session/reset")
async def reset_candidate_session(cid: str):
    get_store().clear_runtime_state(cid)
    _session_store().delete_session(cid)
    return {"status": "ok", "candidate_id": cid}


@app.get("/api/jds")
async def list_jds():
    return get_store().list_jds()


@app.get("/api/jds/{jd_id}")
async def get_jd_detail(jd_id: str):
    return get_store().get_jd(jd_id)


@app.post("/api/candidates/{cid}/mock-interview")
async def mock_interview(cid: str, payload: dict | None = Body(default=None)):
    """Generate and submit a mock interview record."""
    interview_type = (payload or {}).get("interview_type", "tech")
    record = await generate_mock_interview(cid, interview_type)
    relayed = await _relay_to_agent(
        cid,
        {
            "type": "interview_submitted",
            "cid": cid,
            "payload": {
                "record": record.to_dict(),
            },
        },
    )
    if not relayed:
        raise HTTPException(status_code=503, detail="Agent not connected")
    return {"status": "ok", "message": "Mock interview submitted"}


@app.post("/api/candidates/{cid}/interview-complete")
async def interview_complete(cid: str, record: dict):
    relayed = await _relay_to_agent(
        cid,
        {"type": "interview_submitted", "cid": cid, "payload": {"record": record}},
    )
    if not relayed:
        raise HTTPException(status_code=503, detail="Agent not connected")
    return {"status": "ok"}


@app.post("/api/candidates/{cid}/decision")
async def decision(cid: str, payload: dict):
    decision_value = payload.get("decision", "")
    if decision_value not in ("offer", "reject"):
        raise HTTPException(400, "decision must be offer or reject")
    relayed = await _relay_to_agent(
        cid,
        {
            "type": "hr_decision",
            "cid": cid,
            "payload": {"decision": decision_value},
        },
    )
    if not relayed:
        raise HTTPException(status_code=503, detail="Agent not connected")
    return {"status": "ok"}


@app.websocket("/ws/agent")
async def ws_agent(ws: WebSocket):
    """Agent Client connection - receives platform events."""
    global _agent_ws, _agent_outbox, _agent_loop
    await ws.accept()
    outbox: asyncio.Queue = asyncio.Queue()
    _agent_ws = ws
    _agent_outbox = outbox
    _agent_loop = asyncio.get_running_loop()
    logger.info("agent_connected")

    async def send_from_outbox():
        while True:
            event = await outbox.get()
            await ws.send_json(event)

    async def receive_events():
        while True:
            raw = await ws.receive_json()
            event_type = raw.get("type", "")
            cid = raw.get("cid", "")
            event = dict(raw)
            if event_type == "turn_done":
                event.pop("work_log", None)

            if event_type == "turn_done":
                get_store().save_agent_snapshot(
                    cid,
                    {
                        "stage": raw.get("stage", ""),
                        "skill": raw.get("skill", ""),
                        "outcome": raw.get("outcome", ""),
                        "pending": raw.get("pending", ""),
                        "scores": raw.get("scores", {}),
                        "state_snapshot": raw.get("state_snapshot", {}),
                    },
                )
                get_store().append_agent_trace(cid, event)

            if event_type == "agent_log":
                get_store().append_agent_trace(cid, event)
                await _send_to_webui(cid, event)
            elif event_type in ("turn_done", "turn_start", "turn_error"):
                if event_type in ("turn_start", "turn_error"):
                    get_store().append_agent_trace(cid, event)
                await _send_to_webui(cid, event)
            elif event_type == "ping":
                await ws.send_json({"type": "pong"})

    sender_task = asyncio.create_task(send_from_outbox())
    receiver_task = asyncio.create_task(receive_events())
    tasks = {sender_task, receiver_task}

    try:
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_EXCEPTION)
        for task in done:
            task.result()
        for task in pending:
            task.cancel()
    except WebSocketDisconnect:
        logger.info("agent_disconnected")
    except Exception:
        logger.error("agent_error", exc_info=True)
    finally:
        if _agent_ws is ws:
            _agent_ws = None
            _agent_outbox = None
            _agent_loop = None
        for task in tasks:
            task.cancel()
        for task in tasks:
            with contextlib.suppress(asyncio.CancelledError, WebSocketDisconnect):
                await task


@app.websocket("/ws/chat/{candidate_id}")
async def ws_chat(ws: WebSocket, candidate_id: str):
    await ws.accept()
    client_state = ClientState(
        ws=ws,
        outbox=asyncio.Queue(),
        loop=asyncio.get_running_loop(),
    )
    _webui_connections[candidate_id] = ws
    _webui_clients[candidate_id] = client_state

    logger.info(
        f"ws_connected candidate={candidate_id}",
        extra={"event": "ws_connected", "candidate_id": candidate_id},
    )

    async def send_from_outbox():
        while True:
            event = await client_state.outbox.get()
            await ws.send_json(event)

    async def send_event(event: dict):
        try:
            await client_state.outbox.put(event)
        except Exception:
            pass

    async def receive_events():
        while True:
            raw = await ws.receive_json()
            msg_type = raw.get("type", "")

            if msg_type == "send_resume":
                submission = get_store().mark_resume_submitted(
                    candidate_id,
                    resume_id=candidate_id,
                )
                resume_id = submission.get("resume_id", candidate_id)
                source = submission.get("source", "platform")
                await send_event({
                    "type": "resume_submitted",
                    "candidate_id": candidate_id,
                    "resume_id": resume_id,
                    "role": "candidate",
                })
                relayed = await _relay_to_agent(
                    candidate_id,
                    {
                        "type": "resume_available",
                        "cid": candidate_id,
                        "payload": {
                            "resume_id": resume_id,
                            "source": source,
                        },
                    },
                )
                if not relayed:
                    await send_event({"type": "turn_error", "error": "Agent not connected"})
            elif msg_type == "simulate_interview":
                record = await generate_mock_interview(candidate_id, raw.get("interview_type", "tech"))
                relayed = await _relay_to_agent(
                    candidate_id,
                    {
                        "type": "interview_submitted",
                        "cid": candidate_id,
                        "payload": {"record": record.to_dict()},
                    },
                )
                if not relayed:
                    await send_event({"type": "turn_error", "error": "Agent not connected"})
            elif msg_type == "hr_decision":
                decision_value = raw.get("decision", "")
                if decision_value not in ("offer", "reject"):
                    await send_event({"type": "error", "message": "decision must be offer or reject"})
                    continue
                relayed = await _relay_to_agent(
                    candidate_id,
                    {
                        "type": "hr_decision",
                        "cid": candidate_id,
                        "payload": {"decision": decision_value},
                    },
                )
                if not relayed:
                    await send_event({"type": "turn_error", "error": "Agent not connected"})
            elif msg_type == "hr_input":
                content = raw.get("content", "")
                if not content.strip():
                    await send_event({"type": "error", "message": "请输入候选人消息"})
                    continue
                store = get_store()
                resolved_jd_id = store.get_candidate_jd_id(candidate_id)
                supplied_jd_id = raw.get("jd_id", "")
                if supplied_jd_id and resolved_jd_id and supplied_jd_id != resolved_jd_id:
                    await send_event({
                        "type": "error",
                        "message": f"jd_id mismatch: candidate is bound to {resolved_jd_id}",
                    })
                    continue
                logger.info(
                    f"hr_input candidate={candidate_id}",
                    extra={
                        "event": "hr_input",
                        "candidate_id": candidate_id,
                        "content_preview": content[:200],
                    },
                )
                store.append_conversation(
                    candidate_id,
                    role="candidate",
                    content=content,
                    source="webui",
                    meta={"jd_id": resolved_jd_id} if resolved_jd_id else {},
                )
                await send_event({
                    "type": "hr_echo",
                    "content": content,
                    "candidate_id": candidate_id,
                    "role": "candidate",
                })
                relayed = await _relay_to_agent(
                    candidate_id,
                    {
                        "type": "candidate_msg",
                        "cid": candidate_id,
                        "payload": {"text": content, "jd_id": resolved_jd_id},
                    },
                )
                if not relayed:
                    await send_event({"type": "turn_error", "error": "Agent not connected"})
            elif msg_type == "ping":
                await send_event({"type": "pong"})

    sender_task = asyncio.create_task(send_from_outbox())
    receiver_task = asyncio.create_task(receive_events())
    tasks = {sender_task, receiver_task}

    try:
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_EXCEPTION)
        for task in done:
            task.result()
        for task in pending:
            task.cancel()
    except WebSocketDisconnect:
        logger.info(
            f"ws_disconnected candidate={candidate_id}",
            extra={"event": "ws_disconnected", "candidate_id": candidate_id},
        )
    except Exception:
        logger.error(
            f"ws_error candidate={candidate_id}",
            extra={"event": "ws_error", "candidate_id": candidate_id},
            exc_info=True,
        )
    finally:
        if _webui_connections.get(candidate_id) is ws:
            _webui_connections.pop(candidate_id, None)
        if _webui_clients.get(candidate_id) is client_state:
            _webui_clients.pop(candidate_id, None)
        for task in tasks:
            task.cancel()
        for task in tasks:
            with contextlib.suppress(asyncio.CancelledError, WebSocketDisconnect):
                await task


def main():
    import os
    import sys

    import uvicorn

    src_dir = str(Path(__file__).parent.parent)
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)

    reload = os.getenv("WEB_RELOAD", "").lower() == "true"
    uvicorn.run(
        "web.server:app",
        host="0.0.0.0",
        port=8080,
        reload=reload,
        reload_dirs=[src_dir] if reload else None,
    )


if __name__ == "__main__":
    main()
