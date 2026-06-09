"""SceneRouterNode — 场景识别 + workflow 路由映射."""
from graph.state import AgentState
from config.loader import load_settings
from graph.provider import get_llm_provider
from config.logging_setup import get_logger

logger = get_logger("graph.scene_router")

SCENE_TO_WORKFLOW = {
    "greeting": "message_workflow",
    "salary_talk": "message_workflow",
    "ask_resume": "message_workflow",
    "resume_screen": "resume_screen_workflow",
    "interview_invite": "interview_invite_workflow",
    "interview_feedback": "interview_feedback_workflow",
    "follow_up": "message_workflow",
    "objection_handle": "message_workflow",
    "info_query": "message_workflow",
    "general_chat": "message_workflow",
}


async def _call_llm_route(stage: str, conversation: list[dict]) -> dict:
    """调用 LLM Provider 做场景识别（DeepSeek 生产 / Mock 返回固定值）."""
    provider = get_llm_provider()
    return await provider.route_scene(stage, conversation)


async def scene_router_node(state: AgentState) -> AgentState:
    stage = state.get("current_stage", "new_greeting")
    conversation = state.get("conversation", [])

    # Interview stages: skip LLM, route directly to interview simulation
    if stage in ("tech_interview", "hr_interview"):
        return {
            "detected_scene": "interview_sim",
            "scene_confidence": 1.0,
            "intent": "candidate_msg",
            "needs_hr_confirm": False,
            "workflow_target": "interview_sim_workflow",
        }

    limit = 20
    recent = conversation[-limit:]

    result = await _call_llm_route(stage, recent)

    settings = load_settings()
    threshold = settings["agent"]["scene_confidence_threshold"]

    confidence = result.get("confidence", 0.0)
    needs_confirm = confidence < threshold

    scene = result.get("scene_type", "general_chat")
    # Persona is known by the caller (web=candidate, CLI=HR) and set per-turn;
    # fall back to the LLM's guess only when the caller didn't specify it.
    intent = state.get("intent") or result.get("intent", "candidate_msg")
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
        "workflow_target": SCENE_TO_WORKFLOW.get(scene, "message_workflow"),
    }
