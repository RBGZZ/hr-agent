import sys
from pathlib import Path

import pytest

src_dir = str(Path(__file__).parent.parent / "src")
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from runtime.agent import Event
from runtime.jd_context import ensure_jd_context
from runtime.session_store import SessionState, SessionStore


def test_ensure_jd_context_persists_profile_and_memory_on_first_bind(tmp_path):
    store = SessionStore(root=tmp_path)
    state = SessionState(candidate_id="resume_01", current_stage="screen")
    event = Event(type="candidate_msg", payload={"jd_id": "jd_01", "text": "你好"})

    changed = ensure_jd_context(state, event, store)

    assert changed is True
    assert state.profile["jd"]["id"] == "jd_01"
    assert state.profile["jd"]["title"] == "高级Java开发工程师"

    profile = store.load_profile("resume_01")
    assert profile["jd"]["id"] == "jd_01"

    rows = store.read_memory("resume_01")
    assert len(rows) == 1
    assert rows[0]["role"] == "system"
    assert rows[0]["type"] == "jd_context"
    assert rows[0]["stage"] == "screen"
    assert rows[0]["jd"]["id"] == "jd_01"


def test_ensure_jd_context_is_idempotent_for_same_jd(tmp_path):
    store = SessionStore(root=tmp_path)
    state = SessionState(candidate_id="resume_01", current_stage="screen")
    event = Event(type="candidate_msg", payload={"jd_id": "jd_01"})

    first = ensure_jd_context(state, event, store)
    second = ensure_jd_context(state, event, store)

    assert first is True
    assert second is False
    assert len(store.read_memory("resume_01")) == 1


def test_ensure_jd_context_appends_when_jd_changes(tmp_path):
    store = SessionStore(root=tmp_path)
    state = SessionState(candidate_id="resume_01", current_stage="screen")

    ensure_jd_context(state, Event(type="candidate_msg", payload={"jd_id": "jd_01"}), store)
    changed = ensure_jd_context(state, Event(type="candidate_msg", payload={"jd_id": "jd_02"}), store)

    assert changed is True
    rows = store.read_memory("resume_01")
    assert [row["jd"]["id"] for row in rows] == ["jd_01", "jd_02"]
    assert store.load_profile("resume_01")["jd"]["id"] == "jd_02"


def test_ensure_jd_context_uses_existing_profile_jd_when_event_has_no_jd(tmp_path):
    store = SessionStore(root=tmp_path)
    store.save_profile("resume_01", {"jd": {"id": "jd_01", "title": "缓存JD"}})
    state = store.load_state("resume_01")

    changed = ensure_jd_context(state, Event(type="stage_entered", payload={}), store)

    assert changed is False
    assert state.profile["jd"]["id"] == "jd_01"
    assert store.read_memory("resume_01") == []


def test_ensure_jd_context_raises_for_unknown_jd(tmp_path):
    store = SessionStore(root=tmp_path)
    state = SessionState(candidate_id="resume_01", current_stage="screen")

    with pytest.raises(ValueError, match="Unknown jd_id"):
        ensure_jd_context(state, Event(type="candidate_msg", payload={"jd_id": "missing"}), store)
