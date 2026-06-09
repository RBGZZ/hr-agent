"""EntryNode — 会话感知：自动获取候选人信息 + 检简历 + 主动邀请."""
from graph.state import AgentState
from config.logging_setup import get_logger
from tools import get_tool_registry

logger = get_logger("graph.entry")


async def entry_node(state: AgentState) -> AgentState:
    cid = state.get("candidate_id", "")
    registry = get_tool_registry()
    updates: AgentState = {}

    # Initialize defaults
    for key, default in [("conversation", []), ("hr_id", "hr_default"),
                          ("stage_history", []), ("tags", []),
                          ("tool_results", {}), ("tool_call_log", []),
                          ("scores", {}), ("error", None)]:
        if key not in state:
            updates[key] = default

    # Auto-fetch candidate info
    try:
        info = await registry.execute("get_candidate_state", candidate_id=cid)
        updates["candidate_name"] = info.data.get("name", "")
        stage = info.data.get("stage", "new_greeting")
        if "current_stage" not in state:
            updates["current_stage"] = stage
    except Exception:
        updates["candidate_name"] = f"候选人{cid}"
        stage = state.get("current_stage", "new_greeting")

    # Check resume
    has_resume = False
    try:
        resume = await registry.execute("get_candidate_resume", candidate_id=cid)
        has_resume = len(resume.data.get("parsed", {}).get("skills", [])) > 0
    except Exception:
        pass
    updates["has_resume"] = has_resume

    # No resume + candidate message or new greeting → auto-invite
    intent = state.get("intent", "")
    if not has_resume and stage in ("new_greeting", "communicating"):
        if intent in ("candidate_msg", "") or state.get("last_hr_input", ""):
            try:
                await registry.execute("send_message", candidate_id=cid,
                    content="你好，方便发一份简历过来吗？便于我们更好地评估匹配度。")
                updates["tool_call_log"] = [{"tool": "send_message", "action": "auto_invite_resume"}]
            except Exception:
                pass

    # Append HR input to conversation
    last_input = state.get("last_hr_input", "")
    if last_input:
        conversation = list(state.get("conversation", [])) or updates.get("conversation", [])
        conversation.append({"role": "hr", "content": last_input, "timestamp": "now"})
        updates["conversation"] = conversation

    logger.info("entry_node", extra={
        "event": "entry", "candidate_id": cid,
        "stage": str(stage), "has_resume": has_resume,
    })
    return updates
