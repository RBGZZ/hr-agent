"""v3 stage machine: 4 macro stages + structured-outcome transitions + guardrails.

Coexists with v2's pipeline/rules.py until v2 is removed. The LLM decides WITHIN a
skill; transitions BETWEEN stages are computed here from the skill's `finish(outcome)`
and validated against store reality (guardrails).
"""

STAGES = ["communicate", "screen", "interview", "decide"]

# eliminated is a `decide` outcome, not a stage; interview's tech/HR rounds are a
# `round` field inside the session, not separate stages.
_ADVANCE = {
    "communicate": "screen",
    "screen": "interview",
    "interview": "decide",
    "decide": "decide",
}


def advance_stage(stage: str, outcome: str) -> str:
    """Map (stage, outcome) → next stage. Only non-stay outcomes move."""
    if outcome == "stay":
        return stage
    if outcome == "fail":
        return "decide"                 # any interview/screen failure → HR decision (reject rec)
    if outcome in ("advance", "pass"):
        return _ADVANCE.get(stage, stage)
    return stage


def guard(stage: str, target: str, has_resume: bool) -> str:
    """Validate a proposed transition against store reality; block → stay put."""
    if stage == "communicate" and target == "screen" and not has_resume:
        return stage                    # can't screen without a resume in the store
    return target
