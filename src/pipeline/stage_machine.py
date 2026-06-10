"""v3 stage machine: 4 macro stages + structured-outcome transitions.

Coexists with v2's pipeline/rules.py until v2 is removed. The LLM decides WITHIN a
skill; transitions BETWEEN stages are computed here from the skill's `finish(outcome)`.
"""

STAGES = ["screen", "pre_interview", "interview", "decide"]

# eliminated is a `decide` outcome, not a stage.
_ADVANCE = {
    "screen": "pre_interview",
    "pre_interview": "interview",
    "interview": "decide",
    "decide": "decide",
}


def advance_stage(stage: str, outcome: str) -> str:
    """Map (stage, outcome) → next stage. Only non-stay outcomes move."""
    if outcome == "stay":
        return stage
    if outcome == "fail":
        return "decide"                 # any stage failure → HR decision
    if outcome in ("advance", "pass"):
        return _ADVANCE.get(stage, stage)
    return stage
