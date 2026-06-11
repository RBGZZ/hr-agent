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
    assert any(entry["kind"] == "guard" and entry["label"] == "Required tools missing" for entry in result["work_log"])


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


@pytest.mark.asyncio
async def test_agent_loop_returns_observable_work_log_for_tool_call_and_finish():
    class Provider:
        def __init__(self):
            self.actions = [
                {"type": "tool_call", "name": "match_jd", "arguments": {"resume_id": "resume_01", "jd_id": "jd_01"}},
                {"type": "finish", "outcome": "pass", "reply": "匹配度较高"},
            ]

        async def tool_use(self, messages, tools):
            return self.actions.pop(0)

    class Registry:
        async def execute(self, name, **kwargs):
            return ToolResult.ok({"overall_score": 88}, summary="match_score=88")

    skill = Skill(name="screen", description="", allowed_tools=["match_jd"], body="screen")
    result = await run_skill(skill, {"candidate_info": {"candidate_id": "resume_01"}}, Provider(), Registry())

    assert result["work_log"][0]["kind"] == "loop_start"
    assert "ts" in result["work_log"][0]
    assert result["work_log"][1]["kind"] == "model_action"
    assert result["work_log"][2]["kind"] == "tool_call"
    assert result["work_log"][2]["payload"]["name"] == "match_jd"
    assert result["work_log"][2]["payload"]["arguments"] == {"resume_id": "resume_01", "jd_id": "jd_01"}
    assert result["work_log"][3]["kind"] == "tool_result"
    assert result["work_log"][3]["payload"]["status"] == "ok"
    assert result["work_log"][3]["payload"]["summary"] == "match_score=88"
    assert result["work_log"][3]["payload"]["data"] == {"overall_score": 88}
    assert result["work_log"][-1]["kind"] == "finish"
    assert result["work_log"][-1]["payload"]["outcome"] == "pass"
    assert result["work_log"][-1]["payload"]["reply_preview"] == "匹配度较高"


@pytest.mark.asyncio
async def test_agent_loop_previews_large_tool_call_arguments_in_work_log():
    class Provider:
        def __init__(self):
            self.actions = [
                {"type": "tool_call", "name": "match_jd", "arguments": {"resume_text": "x" * 2000}},
                {"type": "finish", "outcome": "pass", "reply": "ok"},
            ]

        async def tool_use(self, messages, tools):
            return self.actions.pop(0)

    class Registry:
        async def execute(self, name, **kwargs):
            return ToolResult.ok({"overall_score": 88})

    skill = Skill(name="screen", description="", allowed_tools=["match_jd"], body="screen")
    result = await run_skill(skill, {}, Provider(), Registry())

    arguments = result["work_log"][2]["payload"]["arguments"]
    assert arguments["truncated"] is True
    assert len(arguments["preview"]) == 1200
    assert result["tool_calls"][0]["arguments"] == {"resume_text": "x" * 2000}


@pytest.mark.asyncio
async def test_agent_loop_records_max_iteration_finish():
    class Provider:
        async def tool_use(self, messages, tools):
            return {"type": "finish", "outcome": "pass"}

    skill = Skill(name="screen", description="", allowed_tools=[], body="screen")
    result = await run_skill(skill, {}, Provider(), FakeRegistry(), max_iters=0)

    assert result["outcome"] == "stay"
    assert result["work_log"][0]["kind"] == "loop_start"
    assert result["work_log"][-1]["kind"] == "finish"
    assert result["work_log"][-1]["label"] == "Max iterations reached"
    assert result["work_log"][-1]["payload"]["outcome"] == "stay"


@pytest.mark.asyncio
async def test_agent_turn_prepends_stage_selection_work_log():
    from runtime.agent import Agent, Event
    from runtime.session_store import SessionState

    class Skills:
        def __init__(self, skill):
            self.skill = skill

        def for_stage(self, stage):
            return self.skill

        def shared_references(self):
            return ""

    skill = Skill(name="screen", description="", allowed_tools=[], body="screen")
    provider = ScriptedProvider([{"type": "finish", "outcome": "stay"}])
    agent = Agent(skills=Skills(skill), provider=provider, tools=FakeRegistry(), has_resume_fn=lambda state: True)
    state = SessionState(candidate_id="resume_01", current_stage="screen")

    _, result = await agent.turn(state, Event(type="candidate_msg", payload={}))

    assert result["work_log"][0]["kind"] == "stage_select"
    assert "ts" in result["work_log"][0]
    assert result["work_log"][0]["payload"] == {
        "stage": "screen",
        "skill": "screen",
        "event_type": "candidate_msg",
    }
    assert result["work_log"][1]["kind"] == "loop_start"


@pytest.mark.asyncio
async def test_agent_turn_injects_structured_jd_info_from_profile(monkeypatch):
    from runtime.agent import Agent, Event
    from runtime.session_store import SessionState

    captured = {}

    async def fake_run_skill(skill, ctx, provider, tools, allowed_tools, required_tools, http_executor=None):
        captured["ctx"] = ctx
        return {"outcome": "stay", "reply": "", "work_log": [], "tool_calls": []}

    class Skills:
        def for_stage(self, stage):
            return Skill(name="screen", description="", allowed_tools=[], required_tools=[], body="screen")

        def shared_references(self):
            return {}

    monkeypatch.setattr("runtime.agent.run_skill", fake_run_skill)

    state = SessionState(
        candidate_id="resume_01",
        current_stage="screen",
        profile={
            "jd": {
                "id": "jd_01",
                "title": "高级Java开发工程师",
                "location": "杭州",
                "salary_range": {"min": 30000, "max": 45000},
                "requirements": {"experience_years_min": 5},
                "description": "负责电商核心交易链路",
                "benefits": ["五险一金"],
            }
        },
    )
    agent = Agent(Skills(), provider=None, tools=None, has_resume_fn=lambda s: True)

    await agent.turn(state, Event(type="candidate_msg", payload={"jd_id": "jd_01"}))

    jd_info = captured["ctx"]["jd_info"]
    assert jd_info["id"] == "jd_01"
    assert jd_info["title"] == "高级Java开发工程师"
    assert jd_info["location"] == "杭州"
    assert jd_info["salary_range"]["min"] == 30000
    assert jd_info["requirements"]["experience_years_min"] == 5
    assert jd_info["description"]
    assert jd_info["benefits"]
