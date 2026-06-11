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


def test_store_get_target_jd():
    store = CandidateStore()
    jd = store.get_target_jd("resume_01")
    assert jd is not None
    assert "id" in jd
    assert "title" in jd


def test_store_get_target_jd_unknown_candidate():
    store = CandidateStore()
    jd = store.get_target_jd("nonexistent")
    assert jd == {}


def test_store_resolves_candidate_jd_id_with_legacy_target_jd():
    store = CandidateStore()
    assert store.get_candidate_jd_id("resume_01") == "jd_01"


def test_store_get_target_jd_returns_full_jd():
    store = CandidateStore()
    jd = store.get_target_jd("resume_01")
    assert jd["id"] == "jd_01"
    assert jd["title"] == "高级Java开发工程师"
    assert "location" in jd
    assert "requirements" in jd
    assert "description" in jd
    assert "benefits" in jd


def test_store_get_resume_supports_candidate_info_shape():
    store = CandidateStore()
    original = store._candidates["resume_01"]
    store._candidates["resume_01"] = {
        "id": "resume_01",
        "candidate_info": {
            "basic": {
                "name": "测试候选人",
                "phone": "13800009999",
                "email": "test@example.com",
                "location": "杭州",
                "current_status": "在职-看机会",
            },
            "job_intention": {
                "expected_title": "高级Java开发工程师",
                "expected_city": "杭州",
                "availability": "1个月",
            },
            "education": [
                {
                    "school": "浙江大学",
                    "degree": "本科",
                    "major": "软件工程",
                    "start_date": "2010-09",
                    "end_date": "2014-06",
                }
            ],
            "experience": [
                {
                    "company": "阿里巴巴",
                    "title": "高级Java工程师",
                    "start_date": "2019-06",
                    "end_date": "至今",
                    "description": "负责交易链路",
                    "tech_stack": ["Java", "Spring Cloud"],
                }
            ],
            "projects": [],
            "skills": [{"name": "Java", "level": "精通", "years": 9}],
            "certifications": [],
        },
        "jd_binding": {"jd_id": "jd_01", "source": "fixture"},
        "test_meta": {"expected_match_level": "high"},
    }
    try:
        resume = store.get_resume("resume_01")
    finally:
        store._candidates["resume_01"] = original

    assert resume["parsed"]["basic"]["name"] == "测试候选人"
    assert resume["parsed"]["job_intention"]["expected_title"] == "高级Java开发工程师"
    assert resume["parsed"]["education"][0]["school"] == "浙江大学"
    assert "test_meta" not in str(resume)


def test_store_list_candidates_exposes_bound_jd_without_test_meta():
    store = CandidateStore()
    row = next(item for item in store.list_candidates() if item["id"] == "resume_01")
    assert row["jd_id"] == "jd_01"
    assert "jd_title" in row
    assert "test_meta" not in row
