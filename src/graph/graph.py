"""LangGraph StateGraph 构建和编译."""
import time
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from graph.state import AgentState
from graph.nodes.entry import entry_node
from graph.nodes.scene_router import scene_router_node
from graph.nodes.tool_dispatcher import tool_dispatcher_node
from graph.nodes.score import score_node
from graph.nodes.response import response_node
from graph.nodes.end import end_node
from graph.edges import route_after_tools, route_after_response


def build_graph() -> StateGraph:
    builder = StateGraph(AgentState)

    builder.add_node("entry", entry_node)
    builder.add_node("scene_router", scene_router_node)
    builder.add_node("tool_dispatcher", tool_dispatcher_node)
    builder.add_node("score", score_node)
    builder.add_node("response", response_node)

    builder.set_entry_point("entry")
    builder.add_edge("entry", "scene_router")
    builder.add_edge("scene_router", "tool_dispatcher")

    builder.add_conditional_edges(
        "tool_dispatcher",
        route_after_tools,
        {"score": "score", "respond": "response"},
    )

    builder.add_edge("score", "response")

    builder.add_conditional_edges(
        "response",
        route_after_response,
        {"continue": "scene_router", "end": END},
    )

    return builder


def compile_graph():
    builder = build_graph()
    memory = MemorySaver()
    return builder.compile(checkpointer=memory)


graph_app = compile_graph()

# ── Streaming support for web UI ─────────────────────────────

ALL_NODES = ["entry", "scene_router", "tool_dispatcher", "score", "response"]


def _make_serializable(obj):
    """递归转换值为 JSON 可序列化类型."""
    if isinstance(obj, dict):
        return {str(k): _make_serializable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_make_serializable(item) for item in obj]
    if hasattr(obj, "isoformat"):
        return obj.isoformat()
    if isinstance(obj, (str, int, float, bool)) or obj is None:
        return obj
    return str(obj)


async def stream_graph(initial_state: AgentState, config: dict):
    """流式执行 Graph，每完成一个节点就 yield 一个事件."""
    start_ts = time.time()

    yield {
        "type": "run_start",
        "nodes": ALL_NODES,
        "timestamp": start_ts,
    }

    accumulated = dict(initial_state)
    step = 0
    node_times: dict[str, float] = {}

    async for chunk in graph_app.astream(initial_state, config):
        node_start = time.time()
        for node_name, state_update in chunk.items():
            accumulated = {**accumulated, **state_update}
            elapsed = round((time.time() - node_start) * 1000)

            node_times[node_name] = elapsed

            clean = _make_serializable(accumulated)

            yield {
                "type": "node_done",
                "node": node_name,
                "step": step,
                "state": clean,
                "duration_ms": elapsed,
                "timestamp": time.time(),
                "key_fields": _extract_key_fields(clean, node_name),
            }
            step += 1

    yield {
        "type": "run_done",
        "total_steps": step,
        "duration_ms": round((time.time() - start_ts) * 1000),
        "node_times": node_times,
        "timestamp": time.time(),
    }


def _extract_key_fields(state: dict, node_name: str) -> dict:
    """从完整 State 中提取当前节点相关的关键字段."""
    extractors = {
        "entry": ["current_stage", "conversation_length"],
        "scene_router": ["detected_scene", "scene_confidence", "intent", "needs_hr_confirm"],
        "tool_dispatcher": ["pending_tools", "tools_called", "stage_changed"],
        "score": ["scores", "match_result"],
        "response": ["pending_response"],
    }
    keys = extractors.get(node_name, [])
    result = {}
    for k in keys:
        if k == "conversation_length":
            conv = state.get("conversation", [])
            result[k] = len(conv) if isinstance(conv, list) else 0
        elif k == "tools_called":
            log = state.get("tool_call_log", [])
            result[k] = [e.get("tool", "?") for e in log] if isinstance(log, list) else []
        elif k == "stage_changed":
            result[k] = state.get("current_stage", "")
        elif k in state:
            result[k] = state[k]
    return result
