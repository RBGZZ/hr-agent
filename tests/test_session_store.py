import json
from pathlib import Path
from runtime.session_store import SessionStore, SessionState


def test_state_roundtrip_and_default(tmp_path):
    store = SessionStore(root=tmp_path)
    assert store.load_state("c1").current_stage == "communicate"   # default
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


def test_memory_tolerates_torn_tail(tmp_path):
    store = SessionStore(root=tmp_path)
    store.append_memory("c1", {"role": "candidate", "content": "ok"})
    with open(tmp_path / "c1" / "memory.jsonl", "a", encoding="utf-8") as f:
        f.write('{"role": "hr", "content": "tor')   # torn line, no newline
    rows = store.read_memory("c1")
    assert len(rows) == 1   # torn tail skipped

