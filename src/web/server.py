"""FastAPI WebSocket 服务 — 驱动 Web 对话页面."""
import asyncio
import json
import traceback
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from graph.graph import stream_graph, ALL_NODES
from graph.state import AgentState

STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(title="BOSS直聘 Agent Web Chat")


@app.get("/")
async def root():
    return FileResponse(STATIC_DIR / "index.html")


@app.websocket("/ws/chat/{candidate_id}")
async def ws_chat(ws: WebSocket, candidate_id: str):
    await ws.accept()
    hr_id = "hr_default"

    async def send_event(event: dict):
        try:
            await ws.send_json(event)
        except Exception:
            pass

    try:
        while True:
            raw = await ws.receive_json()
            msg_type = raw.get("type", "")

            if msg_type == "hr_input":
                content = raw.get("content", "")
                if not content.strip():
                    await send_event({
                        "type": "error",
                        "message": "输入不能为空",
                    })
                    continue

                initial_state: AgentState = {
                    "candidate_id": candidate_id,
                    "hr_id": hr_id,
                    "last_hr_input": content,
                    "current_stage": "screening",
                    "conversation": [
                        {"role": "candidate", "content": "您好，我对这个岗位感兴趣", "timestamp": "2026-06-01T09:00"},
                        {"role": "hr", "content": "你好，请发一份简历", "timestamp": "2026-06-01T09:05"},
                        {"role": "candidate", "content": "好的，这是我的简历...", "timestamp": "2026-06-01T09:10"},
                    ],
                    "batch_remaining": [],
                    "unprocessed_events": [],
                }
                graph_config = {"configurable": {"thread_id": f"candidate_{candidate_id}"}}

                await send_event({
                    "type": "hr_echo",
                    "content": content,
                    "candidate_id": candidate_id,
                })

                try:
                    last_node = "?"
                    async for event in stream_graph(initial_state, graph_config):
                        last_node = event.get("node", last_node)
                        await send_event(event)
                except Exception as exc:
                    await send_event({
                        "type": "run_error",
                        "node": last_node,
                        "error": str(exc),
                        "traceback": traceback.format_exc(),
                    })

            elif msg_type == "ping":
                await send_event({"type": "pong"})

    except WebSocketDisconnect:
        pass
    except Exception:
        pass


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
