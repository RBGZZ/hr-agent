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
