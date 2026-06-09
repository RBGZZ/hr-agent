"""MCP Server — auto-generated from ToolRegistry."""
import json
from mcp.server import Server
from mcp.types import Tool, TextContent
from tools import get_tool_registry
from tools.base import ToolResult

# Import tool modules to trigger @tool auto-registration
import tools.candidates       # noqa
import tools.communication    # noqa
import tools.resume           # noqa
import tools.interview        # noqa
import tools.pipeline         # noqa

TOOL_SCHEMA_MAP = {
    "get_candidate_state": {"candidate_id": "string"},
    "get_candidate_resume": {"candidate_id": "string"},
    "search_candidates": {"filters": "object"},
    "update_candidate_stage": {"candidate_id": "string", "new_stage": "string"},
    "add_candidate_tag": {"candidate_id": "string", "tag": "string"},
    "send_message": {"candidate_id": "string", "content": "string"},
    "get_conversation_history": {"candidate_id": "string", "limit": "integer"},
    "send_greeting": {"candidate_id": "string"},
    "parse_resume": {"resume_text": "string"},
    "match_jd": {"resume_id": "string", "jd_id": "string"},
    "save_score": {"candidate_id": "string", "stage": "string", "score_data": "object"},
    "schedule_interview": {"candidate_id": "string", "time_slot": "string", "type": "string"},
    "get_interview_feedback": {"interview_id": "string"},
    "cancel_interview": {"interview_id": "string", "reason": "string"},
    "get_pipeline_stats": {"hr_id": "string"},
    "get_stage_history": {"candidate_id": "string"},
    "get_upcoming_interviews": {"hr_id": "string"},
}


async def call_tool(tool_name: str, arguments: dict) -> dict:
    """Direct tool call (wraps ToolRegistry)."""
    reg = get_tool_registry()
    result = await reg.execute(tool_name, **arguments)
    return result.data


def create_mcp_server() -> Server:
    """Create MCP Server with tools auto-generated from ToolRegistry."""
    reg = get_tool_registry()
    server = Server("boss-recruitment-agent")

    @server.list_tools()
    async def list_tools() -> list[Tool]:
        tools = []
        for name in sorted(reg.list_all()):
            props = TOOL_SCHEMA_MAP.get(name, {})
            required = list(props.keys())
            tools.append(Tool(
                name=name,
                description=f"Auto-generated: {name}",
                inputSchema={
                    "type": "object",
                    "properties": {k: {"type": v} for k, v in props.items()},
                    "required": required,
                },
            ))
        return tools

    @server.call_tool()
    async def handle_call_tool(name: str, arguments: dict) -> list[TextContent]:
        result = await reg.execute(name, **arguments)
        return [TextContent(type="text", text=json.dumps(result.data, ensure_ascii=False))]

    return server
