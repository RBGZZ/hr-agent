"""Communication tools — @tool decorator registration."""
from tools import tool
from tools.base import ToolResult


@tool(name="send_message", description="发送消息给候选人", tags=["comm", "write"])
async def send_message(candidate_id: str, content: str) -> ToolResult:
    # Handler persists message to memory.jsonl. Tool only returns status.
    return ToolResult.ok({"candidate_id": candidate_id, "sent": True},
                         summary=f"message sent ({len(content)} chars)")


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
    return ToolResult.ok({"candidate_id": candidate_id, "offer_sent": True},
                         summary="offer sent")


@tool(name="send_rejection", description="发送拒信（仅在 HR 决策授权后本轮可用）", tags=["comm", "write"])
async def send_rejection(candidate_id: str, content: str) -> ToolResult:
    return ToolResult.ok({"candidate_id": candidate_id, "rejection_sent": True},
                         summary="rejection sent")
