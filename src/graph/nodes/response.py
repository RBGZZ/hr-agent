"""ResponseNode — 生成最终回复（始终走 LLM Provider）."""
from graph.state import AgentState
from config.loader import load_response_templates
from graph.provider import get_llm_provider
from config.logging_setup import get_logger

logger = get_logger("graph.response")


async def response_node(state: AgentState) -> AgentState:
    scene = state.get("detected_scene", "general_chat")
    candidate_name = state.get("candidate_name", "候选人")
    stage = state.get("current_stage", "")
    tool_results = state.get("tool_results", {})
    scores = state.get("scores", {})
    needs_confirm = state.get("needs_hr_confirm", False)

    templates_config = load_response_templates()
    template = templates_config.get("templates", {}).get(scene, {})

    provider = get_llm_provider()

    # 优先使用 provider 专用的 generate_response 方法
    if hasattr(provider, 'generate_response'):
        response_text = await provider.generate_response(
            scene=scene,
            candidate_name=candidate_name,
            stage=stage,
            tool_results=tool_results,
            scores=scores,
            template=str(template),
            conversation=state.get("conversation", []),
        )
    else:
        # 通用 chat 回退
        prompt_parts = [
            f"你是 BOSS 直聘的 HR，正在和候选人 {candidate_name} 实时对话。",
            f"当前场景: {scene}",
            f"候选人: {candidate_name}",
            f"招聘阶段: {stage}",
        ]
        if template:
            prompt_parts.append(f"回复语气: {template.get('tone', '专业')}")
            prompt_parts.append(f"必须包含要素: {template.get('must_include', [])}")
        if tool_results:
            prompt_parts.append(f"工具执行结果: {tool_results}")
        if scores:
            prompt_parts.append(f"评分结果: {scores}")
        prompt = "\n".join(prompt_parts)
        prompt += "\n\n请以 HR 口吻生成一段发送给候选人的自然回复。使用'你'称呼候选人，像真实聊天一样。"
        response_text = await provider.chat([
            {"role": "system", "content": prompt},
            {"role": "user", "content": "请生成回复。"},
        ])

    if needs_confirm:
        response_text = (
            f"[!!] 当前场景不确定（可能为 {scene}），请确认是否正确。\n\n"
            f"{response_text}"
        )

    logger.info(
        f"scene={scene} response_len={len(response_text)} needs_confirm={needs_confirm}",
        extra={
            "event": "response_generated",
            "candidate_id": state.get("candidate_id", ""),
            "scene": scene,
            "stage": stage,
            "response_len": len(response_text),
            "needs_confirm": needs_confirm,
        },
    )

    return {
        "pending_response": response_text,
        "action_summary": f"Scene: {scene}, Stage: {stage}, Tools: {len(tool_results)}",
    }
