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
    # screen(pass) → pre_interview(advance) → interview(pass) → decide(stay) → hr_decision
    script = [
        {"type": "finish", "outcome": "pass"},                          # screen -> pre_interview
        {"type": "finish", "outcome": "advance"},                       # pre_interview -> interview
        {"type": "finish", "outcome": "pass"},                          # interview -> decide
        {"type": "finish", "outcome": "stay"},                          # decide: await human
        {"type": "tool_call", "name": "send_offer", "arguments": {}},   # hr_decision
        {"type": "finish", "outcome": "stay"},
    ]
    reg = default_registry()
    # ScriptedProvider bypasses required-tools — clear them for e2e
    for s in ("screen", "pre_interview", "interview"):
        reg.get(s).required_tools = {}
    agent = Agent(skills=reg, provider=ScriptedProvider(script),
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
    await step(Event("candidate_msg", {}))
    s4 = await step(Event("candidate_msg", {}))
    assert stages == ["pre_interview", "interview", "decide", "decide"]
    assert s4.pending == "hr_decision"
    assert "send_offer" not in tools.calls            # NOT sent before human decision
    await step(Event("hr_decision", {"decision": "offer"}))
    assert "send_offer" in tools.calls                # sent only after hr_decision


@pytest.mark.asyncio
async def test_restart_recovers_stage(tmp_path):
    reg2 = default_registry()
    for s in ("screen", "pre_interview", "interview"):
        reg2.get(s).required_tools = {}
    agent = Agent(skills=reg2, provider=ScriptedProvider([{"type": "finish", "outcome": "pass"}]),
                  tools=FakeTools(), has_resume_fn=lambda s: True)
    sm = SessionManager(root=tmp_path)

    async def handler(state, event):
        ns, _ = await agent.turn(state, event)
        return ns

    await sm.run("resume_02", Event("candidate_msg", {}), handler)   # screen -> pre_interview (pass), persisted
    recovered = SessionStore(root=tmp_path).load_state("resume_02")
    assert recovered.current_stage == "pre_interview"
