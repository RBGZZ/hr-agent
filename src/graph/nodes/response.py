"""ResponseNode — 生成最终回复."""
from graph.state import AgentState
from config.loader import load_response_templates


async def _get_llm_provider():
    from llm.mock import MockLLMProvider
    return MockLLMProvider()


async def response_node(state: AgentState) -> AgentState:
    scene = state.get("detected_scene", "general_chat")
    candidate_name = state.get("candidate_name", "候选人")
    stage = state.get("current_stage", "")
    tool_results = state.get("tool_results", {})
    scores = state.get("scores", {})
    needs_confirm = state.get("needs_hr_confirm", False)

    templates_config = load_response_templates()
    template = templates_config.get("templates", {}).get(scene, {})

    provider = await _get_llm_provider()

    prompt_parts = [
        "你是 BOSS 直聘的招聘助手。",
        f"当前场景: {scene}",
        f"候选人: {candidate_name}",
        f"招聘阶段: {stage}",
    ]

    if template:
        prompt_parts.append(f"回复风格: {template.get('tone', '专业')}")
        prompt_parts.append(f"必须包含: {template.get('must_include', [])}")

    if tool_results:
        prompt_parts.append(f"工具执行结果: {tool_results}")
    if scores:
        prompt_parts.append(f"评分结果: {scores}")

    prompt = "\n".join(prompt_parts)
    prompt += "\n\n请生成一段自然、专业的回复。"

    response_text = await provider.chat([
        {"role": "system", "content": prompt},
        {"role": "user", "content": "请生成回复。"},
    ])

    if needs_confirm:
        response_text = (
            f"⚠️ 当前场景不确定（可能为 {scene}），请确认是否正确。\n\n"
            f"{response_text}"
        )

    return {
        "pending_response": response_text,
        "action_summary": f"Scene: {scene}, Stage: {stage}, Tools: {len(tool_results)}",
    }
