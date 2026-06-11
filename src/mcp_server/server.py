"""MCP Server — auto-generated from ToolRegistry."""
import json
from mcp.server import Server
from mcp.types import Tool, TextContent
from tool_schemas import TOOL_SCHEMA_MAP
from tools import get_tool_registry
from tools.base import ToolResult

# Import tool modules to trigger @tool auto-registration
import tools.candidates       # noqa
import tools.communication    # noqa
import tools.resume           # noqa
import tools.interview        # noqa
import tools.pipeline         # noqa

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
