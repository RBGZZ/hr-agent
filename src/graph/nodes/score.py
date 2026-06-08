"""ScoreNode — LLM 语义评分."""
from graph.state import AgentState


STAGE_SCORE_TRIGGERS = {
    "screening": "resume_screen",
    "resume_sent": "resume_screen",
    "interviewed": "interview_feedback",
}


async def _get_llm_provider():
    """获取当前 LLM Provider 实例."""
    from llm.mock import MockLLMProvider
    return MockLLMProvider()


async def score_node(state: AgentState) -> AgentState:
    stage = state.get("current_stage", "")
    scene = state.get("detected_scene", "")

    trigger_scene = STAGE_SCORE_TRIGGERS.get(stage)
    if not trigger_scene or scene != trigger_scene:
        return {"scores": state.get("scores", {})}

    provider = await _get_llm_provider()
    scores = dict(state.get("scores", {}))

    tool_results = state.get("tool_results", {})
    resume_data = tool_results.get("get_candidate_resume", {}).get("parsed", {})
    feedback_data = tool_results.get("get_interview_feedback", {})

    jd = {"title": "默认岗位", "requirements": ["相关经验", "技术能力"]}

    if stage == "interviewed":
        conversation = [
            {"role": "system", "content": f"面试反馈: {feedback_data}"}
        ]
    else:
        conversation = state.get("conversation", [])

    result = await provider.score_candidate(
        resume=resume_data,
        jd=jd,
        stage=stage,
        conversation=conversation,
    )

    scores[stage] = result
    return {"scores": scores}
