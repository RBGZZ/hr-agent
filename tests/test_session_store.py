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
