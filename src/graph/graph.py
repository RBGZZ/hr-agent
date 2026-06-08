"""LangGraph StateGraph 构建和编译."""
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
