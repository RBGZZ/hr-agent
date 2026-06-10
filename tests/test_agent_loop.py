import pytest
from runtime.agent_loop import run_skill
from llm.scripted import ScriptedProvider
from skills.loader import Skill
from tools.base import ToolResult


class FakeRegistry:
    def __init__(self):
        self.calls = []

    async def execute(self, name, **kw):
        self.calls.append(name)
        return ToolResult.ok({"ran": name})


@pytest.mark.asyncio
async def test_loop_runs_allowed_tool_then_finishes():
    skill = Skill(name="screen", description="", allowed_tools=["match_jd"], body="screen")
    provider = ScriptedProvider([
        {"type": "tool_call", "name": "match_jd", "arguments": {"resume_id": "c1", "jd_id": "jd_01"}},
        {"type": "finish", "outcome": "pass", "reply": "ok", "audience": "candidate"},
    ])
    reg = FakeRegistry()
    result = await run_skill(skill, ctx={}, provider=provider, registry=reg)
    assert reg.calls == ["match_jd"]
    assert result["outcome"] == "pass" and result["reply"] == "ok"
    assert [t["name"] for t in result["tool_calls"]] == ["match_jd"]


@pytest.mark.asyncio
async def test_loop_rejects_disallowed_tool():
    skill = Skill(name="screen", description="", allowed_tools=["match_jd"], body="screen")
    provider = ScriptedProvider([
        {"type": "tool_call", "name": "schedule_interview", "arguments": {}},
        {"type": "finish", "outcome": "stay"},
    ])
    reg = FakeRegistry()
    result = await run_skill(skill, ctx={}, provider=provider, registry=reg)
    assert reg.calls == []                 # disallowed tool NOT executed
    assert result["outcome"] == "stay"
    assert result["tool_calls"] == []      # nothing executed


@pytest.mark.asyncio
async def test_required_tools_blocks_finish_when_not_met():
    """finish(pass) should be rejected if required tools not called enough times."""
    skill = Skill(name="screen", description="",
                  allowed_tools=["match_jd", "send_message"],
                  required_tools={"match_jd": 1, "send_message": 1},
                  body="screen")
    provider = ScriptedProvider([
        {"type": "tool_call", "name": "match_jd", "arguments": {}},
        {"type": "finish", "outcome": "pass", "reply": "ok", "audience": "candidate"},
    ])
    reg = FakeRegistry()
    result = await run_skill(skill, ctx={}, provider=provider, registry=reg)
    assert reg.calls == ["match_jd"]        # only match_jd executed
    assert result["outcome"] == "stay"      # blocked from passing (script exhausted)


@pytest.mark.asyncio
async def test_stay_bypasses_required_tools_check():
    """finish(stay) should NOT check required-tools."""
    skill = Skill(name="screen", description="",
                  allowed_tools=["send_message"],
                  required_tools={"match_jd": 1},
                  body="screen")
    provider = ScriptedProvider([
        {"type": "tool_call", "name": "send_message", "arguments": {}},
        {"type": "finish", "outcome": "stay", "reply": "hi", "audience": "candidate"},
    ])
    reg = FakeRegistry()
    result = await run_skill(skill, ctx={}, provider=provider, registry=reg)
    assert reg.calls == ["send_message"]
    assert result["outcome"] == "stay"


@pytest.mark.asyncio
async def test_required_tools_allows_finish_when_met():
    """finish(pass) should succeed when all required tools are called."""
    skill = Skill(name="screen", description="",
                  allowed_tools=["match_jd"],
                  required_tools={"match_jd": 1},
                  body="screen")
    provider = ScriptedProvider([
        {"type": "tool_call", "name": "match_jd", "arguments": {}},
        {"type": "finish", "outcome": "pass", "reply": "ok", "audience": "candidate"},
    ])
    reg = FakeRegistry()
    result = await run_skill(skill, ctx={}, provider=provider, registry=reg)
    assert reg.calls == ["match_jd"]
    assert result["outcome"] == "pass"
