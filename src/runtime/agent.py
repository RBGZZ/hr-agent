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

        # L2: Ensure profile has candidate name (from CandidateStore on first load)
        from tools.datastore import get_store
        if not state.profile.get("name"):
            cinfo = get_store().get_candidate(state.candidate_id)
            state.profile["name"] = cinfo.get("name", "")

        # L3: Build conversation text from state.conversation, grouped by stage
        conv_lines = []
        for m in state.conversation[-20:]:
            role = "候选人" if m.get("role") == "candidate" else "HR"
            stage_tag = m.get("stage", "")
            conv_lines.append(f"[{stage_tag}] {role}: {m.get('content', '')}")
        conv_text = "\n".join(conv_lines)

        # Build resume summary from cached profile data
        resume_cached = state.profile.get("resume", {})
        resume_text = ""
        if resume_cached:
            skills = "、".join(resume_cached.get("skills", [])[:8])
            exp = "；".join(f'{e.get("company","")}{e.get("title","")}' for e in resume_cached.get("experience", [])[:3])
            edu = "；".join(f'{e.get("school","")}{e.get("degree","")}{e.get("major","")}' for e in resume_cached.get("education", [])[:2])
            resume_text = f"技能：{skills}。经历：{exp}。教育：{edu}"

        ctx = {
            "stage": state.current_stage,
            "event": {"type": event.type, "payload": event.payload or {}},
            "scores": state.scores,
            "resume_summary": resume_text,
            "candidate_info": {
                "name": state.profile.get("name", ""),
                "current_stage": state.current_stage,
            },
            "jd_info": state.profile.get("jd", {}),
            "conversation": conv_text,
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
