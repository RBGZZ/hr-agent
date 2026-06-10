import pytest
from runtime.agent import Agent, Event
from runtime.session_store import SessionState
from llm.scripted import ScriptedProvider
from skills.loader import Skill
from tools.base import ToolResult


class FakeReg:
    def __init__(self, skills):
        self._m = {s.name: s for s in skills}

    def for_stage(self, stage):
        return self._m[stage]

    def shared_references(self):
        return ""


class FakeTools:
    def __init__(self):
        self.calls = []

    async def execute(self, name, **kw):
        self.calls.append(name)
        return ToolResult.ok({"ran": name})


def _agent(skills, script, has_resume=True):
    return Agent(skills=FakeReg(skills), provider=ScriptedProvider(script),
                 tools=FakeTools(), has_resume_fn=lambda s: has_resume)


@pytest.mark.asyncio
async def test_screen_pass_advances_to_pre_interview():
    agent = _agent([Skill(name="screen", description="", allowed_tools=["match_jd"], body="b")],
                   [{"type": "tool_call", "name": "match_jd", "arguments": {}},
                    {"type": "finish", "outcome": "pass"}])
    state = SessionState(candidate_id="c1", current_stage="screen")
    new_state, result = await agent.turn(state, Event(type="candidate_msg", payload={}))
    assert result["outcome"] == "pass"
    assert new_state.current_stage == "pre_interview"  # screen + pass → pre_interview


@pytest.mark.asyncio
async def test_pre_interview_advance_to_interview():
    agent = _agent([Skill(name="pre_interview", description="", allowed_tools=["schedule_interview"], body="b")],
                   [{"type": "finish", "outcome": "advance"}])
    state = SessionState(candidate_id="c1", current_stage="pre_interview")
    new_state, _ = await agent.turn(state, Event(type="candidate_msg", payload={}))
    assert new_state.current_stage == "interview"   # pre_interview + advance → interview


@pytest.mark.asyncio
async def test_hr_decision_grants_send_tool():
    agent = _agent([Skill(name="decide", description="", allowed_tools=[], body="b")],
                   [{"type": "tool_call", "name": "send_offer", "arguments": {}},
                    {"type": "finish", "outcome": "stay"}])
    state = SessionState(candidate_id="c1", current_stage="decide", pending="hr_decision")
    _, _ = await agent.turn(state, Event(type="hr_decision", payload={"decision": "offer"}))
    assert "send_offer" in agent.tools.calls            # granted this turn


@pytest.mark.asyncio
async def test_no_send_tool_without_hr_decision():
    agent = _agent([Skill(name="decide", description="", allowed_tools=[], body="b")],
                   [{"type": "tool_call", "name": "send_offer", "arguments": {}},
                    {"type": "finish", "outcome": "stay"}])
    state = SessionState(candidate_id="c1", current_stage="decide")
    _, _ = await agent.turn(state, Event(type="candidate_msg", payload={}))
    assert agent.tools.calls == []                      # send_offer rejected (not granted)
