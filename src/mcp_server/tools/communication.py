"""沟通操作 MCP 工具 (Mock 实现)."""
import uuid
from datetime import datetime, timezone


MOCK_CONVERSATIONS: dict[str, list[dict]] = {
    "c001": [
        {"role": "candidate", "content": "您好，我对贵司的Java岗位很感兴趣", "timestamp": "2026-06-01T09:00:00"},
        {"role": "hr", "content": "你好，方便发一份简历吗？", "timestamp": "2026-06-01T09:05:00"},
        {"role": "candidate", "content": "好的，这是我的简历", "timestamp": "2026-06-01T09:10:00"},
    ],
    "c002": [
        {"role": "candidate", "content": "您好，看到您在招Python开发", "timestamp": "2026-06-03T10:00:00"},
    ],
}


def send_message(candidate_id: str, content: str) -> dict:
    msg_id = str(uuid.uuid4())[:8]
    now = datetime.now(timezone.utc).isoformat()
    if candidate_id not in MOCK_CONVERSATIONS:
        MOCK_CONVERSATIONS[candidate_id] = []
    MOCK_CONVERSATIONS[candidate_id].append({
        "role": "hr", "content": content, "timestamp": now,
    })
    return {"message_id": f"msg_{msg_id}", "sent_at": now, "status": "sent"}


def get_conversation_history(candidate_id: str, limit: int = 20) -> list[dict]:
    msgs = MOCK_CONVERSATIONS.get(candidate_id, [])
    return msgs[-limit:]


def send_greeting(candidate_id: str) -> dict:
    templates = [
        "您好，看到您的简历，认为您很适合我们当前在招的岗位，方便聊聊吗？",
        "Hi～注意到您的背景，我们团队正在扩招，有兴趣了解一下吗？",
    ]
    content = templates[0]
    return send_message(candidate_id, content)
