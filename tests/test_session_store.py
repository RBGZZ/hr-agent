import json
from pathlib import Path
from runtime.session_store import SessionStore, SessionState


def test_state_roundtrip_and_default(tmp_path):
    store = SessionStore(root=tmp_path)
    assert store.load_state("c1").current_stage == "screen"   # default
    s = store.load_state("c1")
    s.current_stage = "screen"
    s.scores["screen"] = {"score": 80}
    store.save_state(s)
    again = SessionStore(root=tmp_path).load_state("c1")
    assert again.current_stage == "screen"
    assert again.scores["screen"]["score"] == 80


def test_save_state_is_atomic(tmp_path):
    store = SessionStore(root=tmp_path)
    s = store.load_state("c1")
    store.save_state(s)
    # no leftover temp files after a successful save
    assert list((tmp_path / "c1").glob("*.tmp")) == []
    assert (tmp_path / "c1" / "state.json").exists()


def test_memory_append_and_read(tmp_path):
    store = SessionStore(root=tmp_path)
    store.append_memory("c1", {"stage": "communicate", "role": "candidate", "content": "你好"})
    store.append_memory("c1", {"stage": "communicate", "role": "hr", "content": "请发简历"})
    rows = store.read_memory("c1")
    assert len(rows) == 2 and rows[0]["content"] == "你好"
    assert store.read_memory("c1", since=1)[0]["role"] == "hr"


def test_state_has_conversation_and_profile_defaults():
    state = SessionState(candidate_id="c1")
    assert state.conversation == []
    assert state.profile == {}


def test_load_state_loads_memory_into_conversation(tmp_path):
    store = SessionStore(root=tmp_path)
    store.append_memory("c1", {"role": "candidate", "content": "你好", "stage": "screen"})
    store.append_memory("c1", {"role": "hr", "content": "请发简历", "stage": "screen"})
    state = store.load_state("c1")
    assert len(state.conversation) == 2
    assert state.conversation[0]["role"] == "candidate"
    assert state.conversation[1]["content"] == "请发简历"


def test_load_and_save_profile(tmp_path):
    store = SessionStore(root=tmp_path)
    profile = {"name": "张三", "resume_summary": "3年Python经验"}
    store.save_profile("c1", profile)
    loaded = store.load_profile("c1")
    assert loaded["name"] == "张三"
    assert loaded["resume_summary"] == "3年Python经验"


def test_load_profile_returns_empty_for_new_candidate(tmp_path):
    store = SessionStore(root=tmp_path)
    assert store.load_profile("c1") == {}


def test_memory_entry_has_stage_field(tmp_path):
    from datetime import datetime, timezone
    store = SessionStore(root=tmp_path)
    ts = datetime.now(timezone.utc).isoformat()
    store.append_memory("c1", {"role": "candidate", "content": "你好", "stage": "screen", "ts": ts})
    rows = store.read_memory("c1")
    assert rows[0]["stage"] == "screen"
    assert "ts" in rows[0]


def test_memory_tolerates_torn_tail(tmp_path):
    store = SessionStore(root=tmp_path)
    store.append_memory("c1", {"role": "candidate", "content": "ok"})
    with open(tmp_path / "c1" / "memory.jsonl", "a", encoding="utf-8") as f:
        f.write('{"role": "hr", "content": "tor')   # torn line, no newline
    rows = store.read_memory("c1")
    assert len(rows) == 1   # torn tail skipped


def test_delete_session_removes_candidate_directory(tmp_path):
    store = SessionStore(root=tmp_path)
    state = store.load_state("c1")
    state.current_stage = "decide"
    store.save_state(state)
    store.append_memory("c1", {"role": "candidate", "content": "你好"})

    store.delete_session("c1")

    assert not (tmp_path / "c1").exists()

