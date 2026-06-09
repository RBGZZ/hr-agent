"""SceneRouterNode — 场景识别（始终走 LLM Provider，不使用规则匹配）."""
from graph.state import AgentState
from config.loader import load_settings
from graph.provider import get_llm_provider
from config.logging_setup import get_logger

logger = get_logger("graph.scene_router")


async def _call_llm_route(stage: str, conversation: list[dict]) -> dict:
    """调用 LLM Provider 做场景识别（DeepSeek 生产 / Mock 返回固定值）."""
    provider = get_llm_provider()
    return await provider.route_scene(stage, conversation)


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

    scene = result.get("scene_type", "general_chat")
    intent = result.get("intent", "candidate_msg")
    reason = result.get("reason", "")

    logger.info(
        f"scene={scene} confidence={confidence:.0%} intent={intent}",
        extra={
            "event": "scene_routed",
            "candidate_id": state.get("candidate_id", ""),
            "stage": stage,
            "scene": scene,
            "confidence": round(confidence, 4),
            "intent": intent,
            "needs_confirm": needs_confirm,
            "reason": reason,
        },
    )

    return {
        "detected_scene": scene,
        "scene_confidence": confidence,
        "intent": intent,
        "needs_hr_confirm": needs_confirm,
    }
