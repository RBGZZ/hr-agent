"""MCP Server 入口 — 注册所有 Mock 工具."""
from mcp.server import Server
from mcp.types import Tool, TextContent

from mcp_server.tools.candidates import (
    get_candidate_state, search_candidates, update_candidate_stage,
    add_candidate_tag, get_candidate_resume,
)
from mcp_server.tools.communication import (
    send_message, get_conversation_history, send_greeting,
)
from mcp_server.tools.resume import parse_resume, match_jd, save_score
from mcp_server.tools.interview import (
    schedule_interview, get_interview_feedback, cancel_interview,
)
from mcp_server.tools.pipeline import (
    get_pipeline_stats, get_stage_history, get_upcoming_interviews,
)

TOOL_HANDLERS = {
    "get_candidate_state": get_candidate_state,
    "search_candidates": search_candidates,
    "update_candidate_stage": update_candidate_stage,
    "add_candidate_tag": add_candidate_tag,
    "get_candidate_resume": get_candidate_resume,
    "send_message": send_message,
    "get_conversation_history": get_conversation_history,
    "send_greeting": send_greeting,
    "parse_resume": parse_resume,
    "match_jd": match_jd,
    "save_score": save_score,
    "schedule_interview": schedule_interview,
    "get_interview_feedback": get_interview_feedback,
    "cancel_interview": cancel_interview,
    "get_pipeline_stats": get_pipeline_stats,
    "get_stage_history": get_stage_history,
    "get_upcoming_interviews": get_upcoming_interviews,
}


async def call_tool(tool_name: str, arguments: dict) -> dict:
    """直接调用工具（绕过 MCP 协议，用于 LangGraph Node 内部调用）."""
    handler = TOOL_HANDLERS.get(tool_name)
    if handler is None:
        return {"error": f"Unknown tool: {tool_name}"}
    return handler(**arguments)


def create_mcp_server() -> Server:
    """创建并注册 MCP Server."""
    server = Server("boss-recruitment-agent")

    @server.list_tools()
    async def list_tools() -> list[Tool]:
        return [
            Tool(name="get_candidate_state", description="获取候选人状态信息",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}}, "required": ["candidate_id"]}),
            Tool(name="search_candidates", description="搜索候选人",
                 inputSchema={"type": "object", "properties": {"filters": {"type": "object"}}}),
            Tool(name="update_candidate_stage", description="更新候选人阶段",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}, "new_stage": {"type": "string"}}, "required": ["candidate_id", "new_stage"]}),
            Tool(name="add_candidate_tag", description="添加候选人标签",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}, "tag": {"type": "string"}}, "required": ["candidate_id", "tag"]}),
            Tool(name="get_candidate_resume", description="获取候选人简历",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}}, "required": ["candidate_id"]}),
            Tool(name="send_message", description="发送消息",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}, "content": {"type": "string"}}, "required": ["candidate_id", "content"]}),
            Tool(name="get_conversation_history", description="获取对话历史",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["candidate_id"]}),
            Tool(name="send_greeting", description="发送打招呼",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}}, "required": ["candidate_id"]}),
            Tool(name="parse_resume", description="解析简历",
                 inputSchema={"type": "object", "properties": {"resume_text": {"type": "string"}}, "required": ["resume_text"]}),
            Tool(name="match_jd", description="JD匹配",
                 inputSchema={"type": "object", "properties": {"resume_id": {"type": "string"}, "jd_id": {"type": "string"}}, "required": ["resume_id", "jd_id"]}),
            Tool(name="save_score", description="保存评分",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}, "stage": {"type": "string"}, "score_data": {"type": "object"}}, "required": ["candidate_id", "stage", "score_data"]}),
            Tool(name="schedule_interview", description="安排面试",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}, "time_slot": {"type": "string"}, "type": {"type": "string"}}, "required": ["candidate_id", "time_slot"]}),
            Tool(name="get_interview_feedback", description="获取面试反馈",
                 inputSchema={"type": "object", "properties": {"interview_id": {"type": "string"}}, "required": ["interview_id"]}),
            Tool(name="cancel_interview", description="取消面试",
                 inputSchema={"type": "object", "properties": {"interview_id": {"type": "string"}, "reason": {"type": "string"}}, "required": ["interview_id", "reason"]}),
            Tool(name="get_pipeline_stats", description="获取流程统计",
                 inputSchema={"type": "object", "properties": {"hr_id": {"type": "string"}}, "required": ["hr_id"]}),
            Tool(name="get_stage_history", description="获取阶段历史",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}}, "required": ["candidate_id"]}),
            Tool(name="get_upcoming_interviews", description="获取近期面试",
                 inputSchema={"type": "object", "properties": {"hr_id": {"type": "string"}, "date_range": {"type": "string"}}, "required": ["hr_id"]}),
        ]

    @server.call_tool()
    async def handle_call_tool(name: str, arguments: dict) -> list[TextContent]:
        import json
        result = await call_tool(name, arguments)
        return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False))]

    return server
