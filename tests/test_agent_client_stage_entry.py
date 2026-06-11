import json
import sys
from pathlib import Path

import pytest

src_dir = str(Path(__file__).parent.parent / "src")
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)


class FakeWebSocket:
    def __init__(self):
        self.events = []

    async def send(self, raw):
        self.events.append(json.loads(raw))


class FakeSessions:
    def __init__(self, states):
        self.states = states
        self.events = []

    async def run(self, cid, event, handler):
        self.events.append(event)
        state = self.states.pop(0)
        return await handler(state, event)


class FakeAgent:
    def __init__(self, turns):
        self.turns = turns

    async def turn(self, state, event):
        turn = self.turns.pop(0)
        state.current_stage = turn["stage"]
        return state, turn["result"]


@pytest.mark.asyncio
async def test_agent_client_runs_pre_interview_entry_after_screen_pass():
    from agent_client.main import AgentClient
    from runtime.session_store import SessionState

    client = AgentClient.__new__(AgentClient)
    client.sessions = FakeSessions([
        SessionState(candidate_id="resume_01", current_stage="screen"),
        SessionState(candidate_id="resume_01", current_stage="pre_interview"),
    ])
    client.agent = FakeAgent([
        {
            "stage": "pre_interview",
            "result": {
                "reply": "通过初筛",
                "skill": "screen",
                "outcome": "pass",
                "prior_stage": "screen",
                "next_stage": "pre_interview",
                "tool_calls": [],
                "work_log": [],
            },
        },
        {
            "stage": "pre_interview",
            "result": {
                "reply": "明天下午三点方便吗",
                "skill": "pre_interview",
                "outcome": "stay",
                "prior_stage": "pre_interview",
                "next_stage": "pre_interview",
                "tool_calls": [{"name": "schedule_interview", "arguments": {"candidate_id": "resume_01", "time_slot": "明天下午3点"}}],
                "work_log": [],
            },
        },
    ])
    ws = FakeWebSocket()

    await client.handle_event(ws, {"type": "resume_available", "cid": "resume_01", "payload": {"resume_id": "resume_01"}})

    assert [event.type for event in client.sessions.events] == ["resume_available", "stage_entered"]
    assert client.sessions.events[1].payload == {
        "from_stage": "screen",
        "stage": "pre_interview",
        "trigger_event": "resume_available",
    }
    turn_done = [event for event in ws.events if event["type"] == "turn_done"]
    assert [event["skill"] for event in turn_done] == ["screen", "pre_interview"]
