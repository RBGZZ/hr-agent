"""v3 end-to-end: full pipeline through the single agent + SessionManager, plus
restart recovery. Uses the scriptable provider for determinism and FakeTools so
send_offer/send_rejection are observable without real send tools."""
import pytest
from runtime.agent import Agent, Event
from runtime.session_manager import SessionManager
from skills.loader import default_registry
from llm.scripted import ScriptedProvider
from runtime.session_store import SessionStore
from tools.base import ToolResult


class FakeTools:
    def __init__(self):
        self.calls = []

    async def execute(self, name, **kw):
        self.calls.append(name)
        return ToolResult.ok({"ran": name})


@pytest.mark.asyncio
async def test_full_pipeline_to_offer_human_gated(tmp_path):
    tools = FakeTools()
    script = [
        {"type": "finish", "outcome": "advance"},                       # communicate -> screen
        {"type": "tool_call", "name": "match_jd", "arguments": {}},      # screen
        {"type": "finish", "outcome": "pass"},                          # screen -> interview
        {"type": "finish", "outcome": "pass"},                          # interview (record) -> decide
        {"type": "finish", "outcome": "stay"},                          # decide: await human
        {"type": "tool_call", "name": "send_offer", "arguments": {}},   # hr_decision: authorized
        {"type": "finish", "outcome": "stay"},
    ]
    agent = Agent(skills=default_registry(), provider=ScriptedProvider(script),
                  tools=tools, has_resume_fn=lambda s: True)
    sm = SessionManager(root=tmp_path)
    stages = []

    async def handler(state, event):
        ns, _ = await agent.turn(state, event)
        return ns

    async def step(event):
        ns = await sm.run("resume_01", event, handler)
        stages.append(ns.current_stage)
        return ns

    await step(Event("candidate_msg", {}))
    await step(Event("candidate_msg", {}))
    await step(Event("interview_completed", {"transcript": [{"role": "user", "content": "ans"}]}))
    s4 = await step(Event("candidate_msg", {}))
    assert stages == ["screen", "interview", "decide", "decide"]
    assert s4.pending == "hr_decision"
    assert "send_offer" not in tools.calls            # NOT sent before human decision
    await step(Event("hr_decision", {"decision": "offer"}))
    assert "send_offer" in tools.calls                # sent only after hr_decision


@pytest.mark.asyncio
async def test_restart_recovers_stage(tmp_path):
    agent = Agent(skills=default_registry(), provider=ScriptedProvider([{"type": "finish", "outcome": "advance"}]),
                  tools=FakeTools(), has_resume_fn=lambda s: True)
    sm = SessionManager(root=tmp_path)

    async def handler(state, event):
        ns, _ = await agent.turn(state, event)
        return ns

    await sm.run("resume_02", Event("candidate_msg", {}), handler)   # communicate -> screen, persisted
    # fresh store over the same dir (simulates restart)
    recovered = SessionStore(root=tmp_path).load_state("resume_02")
    assert recovered.current_stage == "screen"
