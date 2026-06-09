"""FastAPI WebSocket 服务 — 驱动 Web 对话页面."""
import asyncio
import json
import traceback
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from graph.graph import stream_graph, ALL_NODES
from graph.state import AgentState
from config.loader import load_settings
from config.logging_setup import setup_logging, get_logger
from tools.datastore import get_store

STATIC_DIR = Path(__file__).parent / "static"

_settings = load_settings()
setup_logging(_settings)

logger = get_logger("web")

app = FastAPI(title="BOSS直聘 Agent Web Chat")


@app.get("/")
async def root():
    return FileResponse(STATIC_DIR / "index.html")


# ── Test Bank REST API ──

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


def _build_initial_state(candidate_id: str, hr_id: str, content: str, conv: list[dict]) -> AgentState:
    return AgentState(
        candidate_id=candidate_id,
        hr_id=hr_id,
        last_hr_input=content,
        current_stage="resume_screening",
        conversation=conv,
        batch_remaining=[],
        unprocessed_events=[],
    )


async def _run_and_stream(ws, send_event, initial_state, candidate_id, logger):
    graph_config = {"configurable": {"thread_id": f"candidate_{candidate_id}"}}
    try:
        last_node = "?"
        async for event in stream_graph(initial_state, graph_config):
            last_node = event.get("node", last_node)
            await send_event(event)
    except Exception as exc:
        logger.error(f"run_error candidate={candidate_id} node={last_node}: {exc}", extra={"event": "run_error"}, exc_info=True)
        await send_event({"type": "run_error", "node": last_node, "error": str(exc), "traceback": traceback.format_exc()})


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
                store = get_store()
                resume = store.get_resume(candidate_id)
                # Build realistic resume message from test bank data
                name_from_edu = ""
                parsed = resume.get("parsed", {})
                if parsed.get("education"):
                    name_from_edu = parsed["education"][0].get("school", "")
                skills_list = [s["name"] for s in parsed.get("skills", [])[:5]]
                resume_msg = "您好，这是我的简历。"
                if name_from_edu:
                    resume_msg += f"我毕业于{name_from_edu}，"
                if skills_list:
                    resume_msg += f"掌握{'、'.join(skills_list)}等技术。"
                resume_msg += "请帮我分析一下匹配度。"

                conv = store.get_conversation(candidate_id) or []
                conv.append({"role": "candidate", "content": resume_msg, "timestamp": "now",
                             "has_resume": True})
                await send_event({"type": "hr_echo", "content": resume_msg, "candidate_id": candidate_id})
                initial_state = _build_initial_state(candidate_id, hr_id, resume_msg, conv)
                await _run_and_stream(ws, send_event, initial_state, candidate_id, logger)

            elif msg_type == "hr_input":
                content = raw.get("content", "")
                if not content.strip():
                    await send_event({
                        "type": "error",
                        "message": "输入不能为空",
                    })
                    continue

                store = get_store()
                conv = store.get_conversation(candidate_id) or [
                    {"role": "candidate", "content": "您好，我对这个岗位感兴趣", "timestamp": "2026-06-01T09:00"},
                ]
                await send_event({"type": "hr_echo", "content": content, "candidate_id": candidate_id})
                logger.info(f"hr_input candidate={candidate_id}", extra={"event": "hr_input", "candidate_id": candidate_id, "content_preview": content[:200]})
                initial_state = _build_initial_state(candidate_id, hr_id, content, conv)
                await _run_and_stream(ws, send_event, initial_state, candidate_id, logger)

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
    import uvicorn

    # 确保 src 在 Python path 中（支持从项目根目录启动）
    src_dir = str(Path(__file__).parent.parent)
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)

    uvicorn.run(
        "web.server:app",
        host="0.0.0.0",
        port=8080,
        reload=True,
        reload_dirs=[src_dir],
    )


if __name__ == "__main__":
    main()
