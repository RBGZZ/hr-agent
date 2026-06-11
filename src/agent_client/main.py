"""Agent Client - standalone process connecting to Server WS"""
import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import websockets

src_dir = str(Path(__file__).parent.parent)
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from runtime.agent import Agent, Event
from runtime.jd_context import ensure_jd_context
from runtime.session_manager import SessionManager
from skills.loader import default_registry
from graph.provider import get_llm_provider
from agent_client.tool_http import HttpToolExecutor
from config.loader import load_settings
from config.logging_setup import setup_logging, get_logger

SERVER_URL = "ws://localhost:8080/ws/agent"
logger = get_logger("agent_client")

STAGE_ENTRY_AUTO_RUN_STAGES = {"pre_interview"}


def _preview_payload(payload, limit: int = 1200) -> dict:
    text = json.dumps(payload or {}, ensure_ascii=False, default=str)
    return {
        "preview": text[:limit],
        "size": len(text),
        "truncated": len(text) > limit,
    }


def _preview_value(value, limit: int = 1200):
    text = json.dumps(value or {}, ensure_ascii=False, default=str)
    if len(text) <= limit:
        return value
    return {
        "preview": text[:limit],
        "size": len(text),
        "truncated": True,
    }


def _preview_tool_calls(tool_calls: list[dict], limit: int = 1200) -> list[dict]:
    previewed = []
    for tool_call in tool_calls or []:
        if not isinstance(tool_call, dict):
            previewed.append(tool_call)
            continue
        safe_call = dict(tool_call)
        safe_call["arguments"] = _preview_value(tool_call.get("arguments", {}), limit=limit)
        previewed.append(safe_call)
    return previewed


def _agent_log_event(cid: str, kind: str, label: str, payload: dict | None = None) -> dict:
    return {
        "type": "agent_log",
        "cid": cid,
        "entry": {
            "ts": datetime.now(timezone.utc).isoformat(),
            "kind": kind,
            "label": label,
            "payload": payload or {},
        },
    }


class PlatformOnlyToolRegistry:
    async def execute(self, name, **params):
        raise RuntimeError(f"AgentClient must call platform tool API, not local tool {name}")


class AgentClient:
    def __init__(self):
        self.sessions = SessionManager()
        self.http_executor = HttpToolExecutor()
        self.agent = Agent(
            skills=default_registry(),
            provider=get_llm_provider(),
            tools=PlatformOnlyToolRegistry(),
            has_resume_fn=lambda s: bool(s.resume or s.profile.get("resume")),
            http_executor=self.http_executor,
        )

    async def emit_log(
        self,
        ws,
        cid: str,
        kind: str,
        label: str,
        payload: dict | None = None,
    ):
        await ws.send(json.dumps(_agent_log_event(cid, kind, label, payload), ensure_ascii=False))

    async def _run_turn(self, ws, cid: str, event: Event):
        logger.info(f"handling event type={event.type} cid={cid}")
        await self.emit_log(ws, cid, "event_received", "Received platform event", {
            "event_type": event.type,
            "payload": _preview_payload(event.payload),
        })
        await ws.send(json.dumps({"type": "turn_start", "cid": cid, "stage": "", "event_type": event.type}, ensure_ascii=False))

        async def handler(state, _event):
            try:
                await self.emit_log(ws, cid, "turn", "Agent turn started", {
                    "stage": state.current_stage,
                    "event_type": _event.type,
                })
                if (_event.payload or {}).get("jd_id"):
                    ensure_jd_context(state, _event, self.sessions.store)
                new_state, result = await self.agent.turn(state, _event)
                for entry in result.get("work_log", []):
                    await ws.send(json.dumps({
                        "type": "agent_log",
                        "cid": cid,
                        "entry": entry,
                    }, ensure_ascii=False))
                turn_result = {
                    "type": "turn_done", "cid": cid,
                    "reply": result.get("reply", ""),
                    "stage": new_state.current_stage,
                    "skill": result.get("skill", ""),
                    "outcome": result.get("outcome", ""),
                    "prior_stage": result.get("prior_stage", ""),
                    "next_stage": result.get("next_stage", ""),
                    "pending": new_state.pending,
                    "tool_calls": _preview_tool_calls(result.get("tool_calls", [])),
                    "scores": new_state.scores,
                    "state_snapshot": {
                        "candidate_name": new_state.profile.get("name", ""),
                        "has_resume": bool(new_state.profile.get("resume") or new_state.resume),
                    },
                }
                logger.info(f"turn_complete cid={cid} stage={new_state.current_stage} outcome={result.get('outcome')}")
                await ws.send(json.dumps(turn_result, ensure_ascii=False))
                return new_state, result
            except Exception as e:
                logger.error(f"turn_error cid={cid}: {e}", exc_info=True)
                await self.emit_log(ws, cid, "error", "Agent turn failed", {"error": str(e)})
                await ws.send(json.dumps({
                    "type": "turn_error",
                    "cid": cid,
                    "error": str(e),
                    "reply": f"Internal error: {e}",
                    "stage": state.current_stage,
                    "outcome": "stay",
                    "tool_calls": [],
                    "scores": state.scores,
                    "state_snapshot": {
                        "candidate_name": state.profile.get("name", ""),
                        "has_resume": bool(state.profile.get("resume") or state.resume),
                    },
                }, ensure_ascii=False))
                return state, {
                    "outcome": "stay",
                    "prior_stage": state.current_stage,
                    "next_stage": state.current_stage,
                }

        captured = {}

        async def capture_handler(state, _event):
            new_state, result = await handler(state, _event)
            captured["state"] = new_state
            captured["result"] = result
            return new_state

        await self.sessions.run(cid, event, capture_handler)
        return captured.get("state"), captured.get("result", {})

    async def handle_event(self, ws, event_dict):
        cid = event_dict.get("cid", "")
        event_type = event_dict.get("type", "")
        payload = event_dict.get("payload", {})
        event = Event(type=event_type, payload=payload)
        state, result = await self._run_turn(ws, cid, event)

        next_stage = result.get("next_stage") or getattr(state, "current_stage", "")
        prior_stage = result.get("prior_stage", "")
        if (
            next_stage in STAGE_ENTRY_AUTO_RUN_STAGES
            and next_stage != prior_stage
            and event_type != "stage_entered"
        ):
            await self._run_turn(
                ws,
                cid,
                Event(
                    type="stage_entered",
                    payload={
                        "from_stage": prior_stage,
                        "stage": next_stage,
                        "trigger_event": event_type,
                    },
                ),
            )

    async def run(self):
        while True:
            try:
                async with websockets.connect(SERVER_URL) as ws:
                    logger.info("connected_to_server")
                    async for raw in ws:
                        event_dict = json.loads(raw)
                        await self.handle_event(ws, event_dict)
            except (websockets.ConnectionClosed, OSError):
                logger.warning("server_disconnected, reconnecting in 2s...")
                await asyncio.sleep(2)

def main():
    settings = load_settings()
    setup_logging(settings)
    client = AgentClient()
    asyncio.run(client.run())

if __name__ == "__main__":
    main()
