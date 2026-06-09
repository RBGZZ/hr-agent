"""ScoreNode — LLM 语义评分."""
from graph.state import AgentState
from graph.provider import get_llm_provider
from config.logging_setup import get_logger

logger = get_logger("graph.score")


STAGE_SCORE_TRIGGERS = {
    "resume_screening": "resume_screen",
    "resume_received": "resume_screen",
    "hr_interview": "interview_feedback",
}


async def score_node(state: AgentState) -> AgentState:
    stage = state.get("current_stage", "")
    scene = state.get("detected_scene", "")

    trigger_scene = STAGE_SCORE_TRIGGERS.get(stage)
    if not trigger_scene or scene != trigger_scene:
        logger.debug(
            f"score_skipped stage={stage} scene={scene}",
            extra={"event": "score_skipped", "stage": stage, "scene": scene},
        )
        return {"scores": state.get("scores", {})}

    provider = get_llm_provider()
    scores = dict(state.get("scores", {}))

    tool_results = state.get("tool_results", {})
    resume_data = tool_results.get("get_candidate_resume", {}).get("parsed", {})
    feedback_data = tool_results.get("get_interview_feedback", {})

    jd = {"title": "默认岗位", "requirements": ["相关经验", "技术能力"]}

    if stage == "hr_interview":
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

    logger.info(
        f"stage={stage} score={result.get('score', 'N/A')}",
        extra={
            "event": "score_computed",
            "candidate_id": state.get("candidate_id", ""),
            "stage": stage,
            "score": result.get("score"),
        },
    )

    return {"scores": scores}
