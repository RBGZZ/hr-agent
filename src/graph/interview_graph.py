"""Interview scoring graph — pure scorer, independent of the conversation graph."""
import time
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from graph.state import AgentState
from graph.nodes.interview.ingest_record import ingest_record_node
from graph.nodes.interview.score import interview_score_node
from graph.nodes.interview.report import report_node
from graph.graph import _make_serializable

INTERVIEW_NODES = ["ingest_record", "interview_score", "report"]


def build_interview_graph() -> StateGraph:
    b = StateGraph(AgentState)
    b.add_node("ingest_record", ingest_record_node)
    b.add_node("interview_score", interview_score_node)
    b.add_node("report", report_node)
    b.set_entry_point("ingest_record")
    b.add_edge("ingest_record", "interview_score")
    b.add_edge("interview_score", "report")
    b.add_edge("report", END)
    return b


def compile_interview_graph():
    return build_interview_graph().compile(checkpointer=MemorySaver())


interview_app = compile_interview_graph()


async def stream_interview_graph(initial_state: AgentState, config: dict):
    start = time.time()
    yield {"type": "run_start", "nodes": INTERVIEW_NODES, "timestamp": start}
    accumulated = dict(initial_state)
    step = 0
    async for chunk in interview_app.astream(initial_state, config):
        for node_name, update in chunk.items():
            accumulated = {**accumulated, **update}
            yield {"type": "node_done", "node": node_name, "step": step,
                   "state": _make_serializable(accumulated),
                   "duration_ms": 0, "timestamp": time.time()}
            step += 1
    yield {"type": "run_done", "total_steps": step,
           "duration_ms": round((time.time() - start) * 1000), "timestamp": time.time()}
