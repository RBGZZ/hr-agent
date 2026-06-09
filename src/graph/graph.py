"""LangGraph StateGraph 构建和编译 — V2 workflow architecture."""
import time
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from graph.state import AgentState
from graph.nodes.entry import entry_node
from graph.nodes.scene_router import scene_router_node
from graph.nodes.workflows import (
    message_workflow_node, resume_screen_workflow_node,
    interview_invite_workflow_node, interview_feedback_workflow_node,
    interview_sim_workflow_node,
)
from graph.nodes.scores import resume_score_node, interview_score_node
from graph.nodes.response import response_node
from graph.nodes.end import end_node
from graph.edges import route_scene_to_workflow, route_after_resume_score, route_after_interview_score


def build_graph() -> StateGraph:
    builder = StateGraph(AgentState)

    builder.add_node("entry", entry_node)
    builder.add_node("scene_router", scene_router_node)
    builder.add_node("message_workflow", message_workflow_node)
    builder.add_node("resume_screen_workflow", resume_screen_workflow_node)
    builder.add_node("interview_invite_workflow", interview_invite_workflow_node)
    builder.add_node("interview_feedback_workflow", interview_feedback_workflow_node)
    builder.add_node("interview_sim_workflow", interview_sim_workflow_node)
    builder.add_node("resume_score", resume_score_node)
    builder.add_node("interview_score", interview_score_node)
    builder.add_node("response", response_node)
    builder.add_node("end", end_node)

    builder.set_entry_point("entry")
    builder.add_edge("entry", "scene_router")

    builder.add_conditional_edges("scene_router", route_scene_to_workflow, {
        "message_workflow": "message_workflow",
        "resume_screen_workflow": "resume_screen_workflow",
        "interview_invite_workflow": "interview_invite_workflow",
        "interview_feedback_workflow": "interview_feedback_workflow",
    })

    builder.add_edge("message_workflow", "response")

    builder.add_edge("resume_screen_workflow", "resume_score")
    builder.add_conditional_edges("resume_score", route_after_resume_score, {
        "interview_sim": "interview_sim_workflow",
        "response": "response",
    })

    builder.add_edge("interview_sim_workflow", "interview_score")
    builder.add_conditional_edges("interview_score", route_after_interview_score, {
        "continue": "interview_sim_workflow",
        "response": "response",
        "offer": "response",
    })

    builder.add_edge("interview_invite_workflow", "response")
    builder.add_edge("interview_feedback_workflow", "interview_score")
    builder.add_edge("response", "end")

    return builder


def compile_graph():
    builder = build_graph()
    memory = MemorySaver()
    return builder.compile(checkpointer=memory)


graph_app = compile_graph()

# ── Streaming support for web UI ─────────────────────────────

ALL_NODES = ["entry", "scene_router", "message_workflow", "resume_screen_workflow",
             "interview_invite_workflow", "interview_feedback_workflow",
             "interview_sim_workflow", "resume_score", "interview_score", "response"]


def _make_serializable(obj):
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
    start_ts = time.time()
    yield {"type": "run_start", "nodes": ALL_NODES, "timestamp": start_ts}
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

            # Emit tool_call events if tool_call_log changed
            prev_log = []
            new_log = accumulated.get("tool_call_log", [])
            if len(new_log) > len(prev_log):
                for entry in new_log[len(prev_log):]:
                    yield {
                        "type": "tool_call_done",
                        "node": node_name,
                        "tool_name": entry.get("tool", "?"),
                        "result": entry.get("result", {}),
                    }

            yield {
                "type": "node_done", "node": node_name, "step": step,
                "state": clean, "duration_ms": elapsed, "timestamp": time.time(),
                "key_fields": _extract_key_fields(clean, node_name),
            }
            step += 1

    yield {
        "type": "run_done", "total_steps": step,
        "duration_ms": round((time.time() - start_ts) * 1000),
        "node_times": node_times, "timestamp": time.time(),
    }


def _extract_key_fields(state: dict, node_name: str) -> dict:
    extractors = {
        "entry": ["current_stage", "conversation_length", "has_resume", "candidate_name"],
        "scene_router": ["detected_scene", "scene_confidence", "intent", "workflow_target"],
        "message_workflow": ["tools_called"],
        "resume_screen_workflow": ["tools_called"],
        "interview_invite_workflow": ["tools_called", "stage_changed"],
        "interview_feedback_workflow": ["tools_called"],
        "interview_sim_workflow": ["interview_transcript_length"],
        "resume_score": ["scores"],
        "interview_score": ["scores"],
        "response": ["pending_response"],
    }
    keys = extractors.get(node_name, [])
    result = {}
    for k in keys:
        if k == "conversation_length":
            conv = state.get("conversation", [])
            result[k] = len(conv) if isinstance(conv, list) else 0
        elif k == "interview_transcript_length":
            t = state.get("interview_transcript", [])
            result[k] = len(t) if isinstance(t, list) else 0
        elif k == "tools_called":
            log = state.get("tool_call_log", [])
            result[k] = [e.get("tool", "?") for e in log] if isinstance(log, list) else []
        elif k == "stage_changed":
            result[k] = state.get("current_stage", "")
        elif k in state:
            result[k] = state[k]
    return result
