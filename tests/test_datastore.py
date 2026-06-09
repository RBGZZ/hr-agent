"""CandidateStore tests."""
from tools.datastore import CandidateStore


def test_store_loads_resumes():
    store = CandidateStore()
    assert len(store._candidates) >= 16
    c = store.get_candidate("resume_01")
    assert c["name"] == "张三"


def test_store_get_resume():
    store = CandidateStore()
    r = store.get_resume("resume_01")
    assert "parsed" in r
    assert len(r["parsed"]["skills"]) >= 5
    assert r["parsed"]["education"][0]["school"] == "清华大学"


def test_store_has_resume():
    store = CandidateStore()
    assert store.has_resume("resume_01") is True
    assert store.has_resume("fake_id") is False


def test_store_send_message_adds_to_conversation():
    store = CandidateStore()
    store.send_message("c001", "请发一份简历")
    conv = store.get_conversation("c001")
    assert len(conv) >= 2


def test_store_send_message_auto_reply_for_resume():
    store = CandidateStore()
    store.send_message("c001", "方便发来简历看看吗")
    conv = store.get_conversation("c001")
    candidate_msgs = [m for m in conv if m["role"] == "candidate"]
    assert len(candidate_msgs) >= 1


def test_store_list_candidates():
    store = CandidateStore()
    lst = store.list_candidates()
    assert len(lst) >= 16
    assert lst[0]["id"] == "resume_01"
    assert "skills" in lst[0]


def test_store_list_jds():
    store = CandidateStore()
    lst = store.list_jds()
    assert len(lst) >= 16
    assert "salary_range" in lst[0]
