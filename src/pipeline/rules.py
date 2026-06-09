"""Pure stage-transition rules shared by both agents.

Terminal outcomes (offer_pending, eliminated) are decision gates — the SEND of
offer/rejection is a human action, never automated. This function only computes
the next pipeline stage.
"""

_PASS_TRANSITIONS = {
    "tech_interview": "hr_interview",
    "hr_interview": "offer_pending",
}


def next_stage(current_stage: str, verdict: str) -> str:
    if verdict == "fail":
        return "eliminated"
    return _PASS_TRANSITIONS.get(current_stage, current_stage)
