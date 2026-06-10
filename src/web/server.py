"""FastAPI WebSocket + REST 服务 — v3 单 Agent 技能运行时."""
import asyncio
import json
import traceback
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.responses import FileResponse

from runtime.agent import Agent, Event
from runtime.session_store import SessionState
from runtime.session_manager import SessionManager
from skills.loader import default_registry
from graph.provider import get_llm_provider
from tools import get_tool_registry
from tools.datastore import get_store
from tools.interview_source import generate_mock_interview
from config.loader import load_settings
from config.logging_setup import setup_logging, get_logger

STATIC_DIR = Path(__file__).parent / "static"

_settings = load_settings()
setup_logging(_settings)

logger = get_logger("web")

app = FastAPI(title="BOSS直聘 Agent Web Chat — v3")

# ── Module-level singletons (lazy-init in first request for testability) ──

_provider = None
_registry = None
_tools = None
_sessions = None
_agent = None


def _get_provider():
    global _provider
    if _provider is None:
        _provider = get_llm_provider()
    return _provider


def _get_skills():
    global _registry
    if _registry is None:
        _registry = default_registry()
    return _registry


def _get_tools():
    global _tools
    if _tools is None:
        _tools = get_tool_registry()
    return _tools


def _get_sessions():
    global _sessions
    if _sessions is None:
        _sessions = SessionManager()
    return _sessions


def _get_agent():
    global _agent
    if _agent is None:
        _agent = Agent(
            skills=_get_skills(),
            provider=_get_provider(),
            tools=_get_tools(),
            has_resume_fn=lambda s: get_store().has_resume(s.candidate_id),
        )
    return _agent


# ── Shared turn runner ──


async def _run_single(cid: str, event: Event):
    """Run a single Agent.turn. Returns (state, result)."""
    sessions = _get_sessions()
    _captured = {}

    async def handler(state, _event):
        new_state, result = await _get_agent().turn(state, _event)
        ts = datetime.now(timezone.utc).isoformat()
        stage = new_state.current_stage
        mem_store = sessions._store

        # L3: Persist conversation to memory.jsonl + state.conversation
        if _event.type == "candidate_msg":
            text = (_event.payload or {}).get("text", "")
            if text:
                entry = {"role": "candidate", "content": text, "stage": stage, "ts": ts}
                new_state.conversation.append(entry)
                mem_store.append_memory(state.candidate_id, entry)

        # Record Agent's send_message calls from tool_calls
        tcs = result.get("tool_calls", [])
        for tc in tcs:
            name = tc.get("name") if isinstance(tc, dict) else tc
            if name == "send_message":
                args = tc.get("arguments", {}) if isinstance(tc, dict) else {}
                content = args.get("content", "")
                if content:
                    entry = {"role": "hr", "content": content, "stage": stage, "ts": ts}
                    new_state.conversation.append(entry)
                    mem_store.append_memory(state.candidate_id, entry)

        # L2: Sync profile from CandidateStore on first turn
        if not new_state.profile.get("name"):
            cinfo = get_store().get_candidate(state.candidate_id)
            new_state.profile["name"] = cinfo.get("name", "")
        if not new_state.profile.get("jd"):
            jd = get_store().get_target_jd(state.candidate_id)
            if jd:
                new_state.profile["jd"] = jd

        # L2: Cache resume structured data in profile on first get_candidate_resume call
        if not new_state.profile.get("resume"):
            tcs = result.get("tool_calls", [])
            called_resume = any(
                (t.get("name") if isinstance(t, dict) else t) == "get_candidate_resume"
                for t in tcs
            )
            if called_resume:
                resume = get_store().get_resume(state.candidate_id)
                parsed = resume.get("parsed", {})
                new_state.profile["resume"] = {
                    "skills": [s.get("name", "") for s in parsed.get("skills", [])],
                    "experience": [
                        {"company": e.get("company", ""), "title": e.get("title", ""),
                         "description": e.get("description", "")}
                        for e in parsed.get("experience", [])
                    ],
                    "education": [
                        {"school": e.get("school", ""), "degree": e.get("degree", ""),
                         "major": e.get("major", "")}
                        for e in parsed.get("education", [])
                    ],
                }

        # Sync scores from CandidateStore → SessionState for persistence
        scores = get_store().get_scores(state.candidate_id)
        if scores:
            new_state.scores.update(scores)

        _captured["data"] = result
        return new_state

    state = await sessions.run(cid, event, handler)
    return state, _captured.get("data", {})


async def _run_turn(cid: str, event: Event, max_chain: int = 4):
    """Run Agent.turn through SessionManager, auto-chaining when stage advances.
    Merges tool_calls from all turns so the trace panel shows every step."""
    state = result = None
    all_tool_calls = []
    for _ in range(max_chain):
        state, result = await _run_single(cid, event)
        all_tool_calls.extend(result.get("tool_calls", []))
        prior = result.get("prior_stage", "")
        if state.current_stage == prior or state.current_stage == "decide":
            break
    if result:
        result["tool_calls"] = all_tool_calls
    return state, result


# ── Pages ──


@app.get("/")
async def root():
    return FileResponse(
        STATIC_DIR / "index.html",
        headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
    )


# ── Test Bank REST API (unchanged from v2) ──


@app.get("/api/candidates")
async def list_candidates():
    return get_store().list_candidates()


@app.get("/api/candidates/{cid}")
async def get_candidate_detail(cid: str):
    store = get_store()
    resume = store.get_resume(cid)
    info = store.get_candidate(cid)
    return {"info": info, "resume": resume}


@app.get("/api/jds")
async def list_jds():
    return get_store().list_jds()


@app.get("/api/jds/{jd_id}")
async def get_jd_detail(jd_id: str):
    return get_store().get_jd(jd_id)


# ── Dev: mock interview record generator (kept from v2) ──


@app.post("/api/candidates/{cid}/mock-interview")
async def mock_interview(cid: str, body: dict | None = None):
    itype = (body or {}).get("interview_type", "tech")
    rec = await generate_mock_interview(cid, itype)
    return {"interview_id": rec.interview_id, "record": rec.to_dict()}


# ── v3 Session API ──


@app.get("/api/candidates/{cid}/conversation")
async def get_conversation(cid: str):
    """Return the candidate's chat conversation history."""
    msgs = _get_sessions()._store.read_memory(cid)
    return {"candidate_id": cid, "messages": msgs}


@app.get("/api/candidates/{cid}/session")
async def get_session(cid: str):
    """Return the v3 session view: stage, pending, scores, memory."""
    store = _get_sessions()._store
    state = store.load_state(cid)
    memory = store.read_memory(cid, since=state.compaction.get("offset", 0))

    return {
        "candidate_id": cid,
        "current_stage": state.current_stage,
        "pending": state.pending,
        "scores": state.scores,
        "records": {k: v for k, v in state.records.items()},
        "resume_summary": state.resume.get("summary", ""),
        "memory": memory[-20:],         # last 20 entries for the session view
        "updated_at": state.updated_at,
    }


# ── v3 Event Doors ──


@app.post("/api/candidates/{cid}/interview-complete")
async def interview_complete(cid: str, body: dict | None = None):
    """Submit a completed interview record; triggers the interview skill's scoring branch."""
    # H2: Validate candidate is in interview stage
    state = _get_sessions()._store.load_state(cid)
    if state.current_stage != "interview":
        raise HTTPException(status_code=400, detail="Candidate not in interview stage")

    record = (body or {}).get("record", {})
    if not record:
        # Auto-generate for dev convenience
        gen = await generate_mock_interview(cid, "tech")
        record = gen.to_dict()

    event = Event(type="interview_completed", payload={"record": record})
    state, result = await _run_turn(cid, event)

    return {
        "current_stage": state.current_stage,
        "pending": state.pending,
        "skill": result.get("skill", ""),
        "outcome": result.get("outcome", ""),
        "reply": result.get("reply", ""),
        "tool_calls": result.get("tool_calls", []),
        "scores": state.scores,
    }


@app.post("/api/candidates/{cid}/decision")
async def hr_decision(cid: str, body: dict | None = None):
    """HR submits offer/reject decision — the ONLY path that grants send tools."""
    decision = (body or {}).get("decision", "stay")
    if decision not in ("offer", "reject"):
        raise HTTPException(status_code=400, detail="decision must be 'offer' or 'reject'")

    # H2: Validate pending state before accepting decision
    state = _get_sessions()._store.load_state(cid)
    if state.pending != "hr_decision":
        raise HTTPException(status_code=400, detail="No pending decision for this candidate")

    event = Event(type="hr_decision", payload={"decision": decision})
    state, result = await _run_turn(cid, event)

    return {
        "current_stage": state.current_stage,
        "pending": state.pending,
        "skill": result.get("skill", ""),
        "outcome": result.get("outcome", ""),
        "reply": result.get("reply", ""),
        "tool_calls": result.get("tool_calls", []),
        "audience": result.get("audience", "candidate"),
    }


# ── WebSocket: real-time chat ──


@app.websocket("/ws/chat/{candidate_id}")
async def ws_chat(ws: WebSocket, candidate_id: str):
    await ws.accept()
    hr_id = "hr_default"

    logger.info(
        f"ws_connected candidate={candidate_id}",
        extra={"event": "ws_connected", "candidate_id": candidate_id},
    )

    async def send_event(event: dict):
        try:
            await ws.send_json(event)
        except Exception:
            pass

    try:
        while True:
            raw = await ws.receive_json()
            msg_type = raw.get("type", "")

            if msg_type == "send_resume":
                # Build a rich resume message so the LLM sees content directly
                store = get_store()
                r = store.get_resume(candidate_id)
                rt = r.get("resume_text", "")
                jd = store.get_target_jd(candidate_id)
                jd_title = jd.get("title", "相关岗位") if jd else "相关岗位"
                resume_msg = f"您好，我投递的是{jd_title}。以下是我的简历：{rt}。请帮我评估匹配度。"

                # Echo candidate message to chat
                await send_event({"type": "hr_echo", "content": resume_msg, "candidate_id": candidate_id, "role": "candidate"})
                await send_event({"type": "turn_start", "stage": _get_sessions()._store.load_state(candidate_id).current_stage, "event_type": "candidate_msg"})

                event = Event(type="candidate_msg", payload={"text": resume_msg})
                try:
                    state, result = await _run_turn(candidate_id, event)
                    await send_event({
                        "type": "turn_done",
                        "reply": result.get("reply", ""),
                        "stage": state.current_stage,
                        "prior_stage": result.get("prior_stage", ""),
                        "skill": result.get("skill", ""),
                        "outcome": result.get("outcome", ""),
                        "tool_calls": result.get("tool_calls", []),
                        "pending": state.pending,
                        "scores": state.scores,
                    })
                except Exception as exc:
                    logger.error(f"turn_error candidate={candidate_id}: {exc}", exc_info=True)
                    await send_event({"type": "turn_error", "error": str(exc), "traceback": traceback.format_exc()})

            elif msg_type == "hr_input":
                content = raw.get("content", "")
                if not content.strip():
                    await send_event({"type": "error", "message": "输入不能为空"})
                    continue

                logger.info(f"hr_input candidate={candidate_id}", extra={"event": "hr_input", "candidate_id": candidate_id, "content_preview": content[:200]})

                # Echo candidate message
                await send_event({"type": "hr_echo", "content": content, "candidate_id": candidate_id, "role": "candidate"})
                await send_event({"type": "turn_start", "stage": _get_sessions()._store.load_state(candidate_id).current_stage, "event_type": "candidate_msg"})

                event = Event(type="candidate_msg", payload={"text": content})
                try:
                    state, result = await _run_turn(candidate_id, event)
                    await send_event({
                        "type": "turn_done",
                        "reply": result.get("reply", ""),
                        "stage": state.current_stage,
                        "prior_stage": result.get("prior_stage", ""),
                        "skill": result.get("skill", ""),
                        "outcome": result.get("outcome", ""),
                        "tool_calls": result.get("tool_calls", []),
                        "pending": state.pending,
                        "scores": state.scores,
                    })
                except Exception as exc:
                    logger.error(f"turn_error candidate={candidate_id}: {exc}", exc_info=True)
                    await send_event({"type": "turn_error", "error": str(exc), "traceback": traceback.format_exc()})

            elif msg_type == "ping":
                await send_event({"type": "pong"})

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


def main():
    import sys
    import os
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
