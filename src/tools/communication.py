"""Communication tools — @tool decorator registration."""
from tools import tool
from tools.base import ToolResult
from tools.datastore import get_store


@tool(name="send_message", description="发送消息 (含候选人自动回复模拟)", tags=["comm", "write"])
async def send_message(candidate_id: str, content: str) -> ToolResult:
    store = get_store()
    result = store.send_message(candidate_id, content)
    return ToolResult.ok(result, summary="sent with auto-reply")


@tool(name="get_conversation_history", description="获取对话历史", tags=["comm", "read"])
async def get_conversation_history(candidate_id: str, limit: int = 20) -> ToolResult:
    store = get_store()
    msgs = store.get_conversation(candidate_id, limit)
    return ToolResult.ok({"messages": msgs}, summary=f"{len(msgs)} messages")


@tool(name="send_greeting", description="发送打招呼", tags=["comm", "write"])
async def send_greeting(candidate_id: str) -> ToolResult:
    return await send_message(candidate_id=candidate_id,
        content="您好，看到您的简历认为您很适合我们当前在招的岗位，方便聊聊吗？")


@tool(name="send_offer", description="发送 offer（仅在 HR 决策授权后本轮可用）", tags=["comm", "write"])
async def send_offer(candidate_id: str, content: str) -> ToolResult:
    result = get_store().record_outbound(candidate_id, content)
    return ToolResult.ok(result, summary="offer sent")


@tool(name="send_rejection", description="发送拒信（仅在 HR 决策授权后本轮可用）", tags=["comm", "write"])
async def send_rejection(candidate_id: str, content: str) -> ToolResult:
    result = get_store().record_outbound(candidate_id, content)
    return ToolResult.ok(result, summary="rejection sent")
