"""The single agent's per-turn orchestrator: load the stage's skill, run the tool-use
loop (granting send tools only on hr_decision), then advance the stage via the machine
+ guardrails. The LLM is autonomous WITHIN a skill; transitions BETWEEN stages are
structured (finish outcome) and validated (guard)."""
from dataclasses import dataclass
from runtime.agent_loop import run_skill
from pipeline.stage_machine import advance_stage

SEND_TOOLS = ["send_offer", "send_rejection"]


@dataclass
class Event:
    type: str                # candidate_msg | interview_completed | hr_decision
    payload: dict = None


class Agent:
    def __init__(self, skills, provider, tools, has_resume_fn):
        self.skills = skills            # SkillRegistry (or duck-typed)
        self.provider = provider
        self.tools = tools              # ToolRegistry executor
        self.has_resume_fn = has_resume_fn

    async def turn(self, state, event: Event):
        skill = self.skills.for_stage(state.current_stage)

        # Human gate: send tools exist ONLY on an HR-authorized event, this turn only.
        turn_tools = list(skill.allowed_tools)
        if event.type == "hr_decision":
            turn_tools = turn_tools + SEND_TOOLS

        # Pre-fetch candidate info from store so the LLM knows the name / resume
        # status without needing to call get_candidate_state every turn.
        from tools.datastore import get_store
        cinfo = get_store().get_candidate(state.candidate_id)

        ctx = {
            "stage": state.current_stage,
            "event": {"type": event.type, "payload": event.payload or {}},
            "scores": state.scores,
            "resume_summary": state.resume.get("summary", ""),
            "candidate_info": cinfo,
            "refs": self.skills.shared_references(),
        }
        result = await run_skill(skill, ctx, self.provider, self.tools, allowed_tools=turn_tools, required_tools=skill.required_tools)

        # Structured transition (no guard — screen skill checks resume internally).
        prev_stage = state.current_stage
        target = advance_stage(state.current_stage, result.get("outcome", "stay"))
        state.current_stage = target

        if event.type == "hr_decision":
            state.pending = ""
        elif state.current_stage == "decide":
            state.pending = "hr_decision"

        # Enrich result with skill identity + transition info for trace display.
        result["skill"] = skill.name
        result["next_stage"] = state.current_stage
        result["prior_stage"] = prev_stage

        return state, result
