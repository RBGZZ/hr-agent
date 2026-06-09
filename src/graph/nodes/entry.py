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

    # Auto-fetch candidate info — store is the source of truth for stage
    try:
        info = await registry.execute("get_candidate_state", candidate_id=cid)
        updates["candidate_name"] = info.data.get("name", "")
        stage = info.data.get("stage", "new_greeting")
        updates["current_stage"] = stage            # always trust the store
    except Exception:
        updates["candidate_name"] = f"候选人{cid}"
        stage = state.get("current_stage", "new_greeting")
        updates["current_stage"] = stage

    # Check resume
    has_resume = False
    try:
        resume = await registry.execute("get_candidate_resume", candidate_id=cid)
        has_resume = len(resume.data.get("parsed", {}).get("skills", [])) > 0
    except Exception:
        pass
    updates["has_resume"] = has_resume

    # Auto-invite resume — only on candidate-initiated messages, not HR screening commands
    intent = state.get("intent", "")
    last_input = state.get("last_hr_input", "")
    if not has_resume and stage in ("new_greeting", "communicating"):
        # Only auto-invite when: candidate sent a message, or HR sent a greeting (not a screening command)
        is_candidate_msg = (intent == "candidate_msg")
        is_hr_greeting = (not last_input or any(kw in last_input for kw in ["你好", "您好", "hello", "hi", "聊", "打招呼"]))
        if is_candidate_msg or is_hr_greeting:
            try:
                await registry.execute("send_message", candidate_id=cid,
                    content="你好！方便发一份简历过来吗？看到你的背景挺感兴趣的，收到简历后我可以帮你分析匹配度。")
                updates["tool_call_log"] = [{"tool": "send_message", "action": "auto_invite_resume"}]
            except Exception:
                pass

    # Append the operator's input to conversation. Role depends on persona:
    # web operator role-plays the candidate (intent=candidate_msg → role=candidate);
    # CLI/HR operator issues HR commands (default → role=hr).
    last_input = state.get("last_hr_input", "")
    if last_input:
        msg_role = "candidate" if state.get("intent") == "candidate_msg" else "hr"
        conversation = list(state.get("conversation", [])) or updates.get("conversation", [])
        conversation.append({"role": msg_role, "content": last_input, "timestamp": "now"})
        updates["conversation"] = conversation

    logger.info("entry_node", extra={
        "event": "entry", "candidate_id": cid,
        "stage": str(stage), "has_resume": has_resume,
    })
    return updates
