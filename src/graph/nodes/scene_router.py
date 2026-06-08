"""SceneRouterNode — 场景识别."""
from graph.state import AgentState
from config.loader import load_settings
from graph.provider import get_llm_provider


def _keyword_fallback(stage: str, conversation: list[dict]) -> dict:
    """关键词兜底——当 LLM 不可用时做简单规则匹配."""
    conv_text = " ".join(
        m.get("content", "") for m in conversation[-5:]
    )
    if any(kw in conv_text for kw in ["匹配", "简历", "筛选", "JD", "岗位", "评估"]):
        return {"scene_type": "resume_screen", "confidence": 0.6, "intent": "hr_active", "reason": "keyword: resume_screen"}
    if any(kw in conv_text for kw in ["面试", "邀约", "安排"]):
        return {"scene_type": "interview_invite", "confidence": 0.6, "intent": "hr_active", "reason": "keyword: interview"}
    if any(kw in conv_text for kw in ["薪资", "待遇", "工资", "薪酬"]):
        return {"scene_type": "salary_talk", "confidence": 0.6, "intent": "candidate_msg", "reason": "keyword: salary"}
    if any(kw in conv_text for kw in ["发一份简历", "发简历", "投递"]):
        return {"scene_type": "ask_resume", "confidence": 0.6, "intent": "hr_active", "reason": "keyword: ask_resume"}
    return {"scene_type": "general_chat", "confidence": 0.5, "intent": "candidate_msg", "reason": "fallback"}


async def _call_llm_route(stage: str, conversation: list[dict]) -> dict:
    """调用 LLM 做场景识别。生产用 DeepSeek，Mock 时用关键词兜底."""
    try:
        provider = get_llm_provider()
        # 如果 provider 有 route_scene 方法（DeepSeek），使用它
        if hasattr(provider, 'route_scene'):
            return await provider.route_scene(stage, conversation)
    except Exception:
        pass
    return _keyword_fallback(stage, conversation)


async def scene_router_node(state: AgentState) -> AgentState:
    stage = state.get("current_stage", "new_greeting")
    conversation = state.get("conversation", [])

    limit = 20
    recent = conversation[-limit:]

    result = await _call_llm_route(stage, recent)

    settings = load_settings()
    threshold = settings["agent"]["scene_confidence_threshold"]

    confidence = result.get("confidence", 0.0)
    needs_confirm = confidence < threshold

    return {
        "detected_scene": result.get("scene_type", "general_chat"),
        "scene_confidence": confidence,
        "intent": result.get("intent", "candidate_msg"),
        "needs_hr_confirm": needs_confirm,
    }
