import re
import sys
from pathlib import Path

import yaml

src_dir = str(Path(__file__).parent.parent / "src")
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

FIXTURES = Path(__file__).parent / "test_data" / "fixtures"
MONTH_RE = re.compile(r"^\d{4}-\d{2}$|^至今$")


def _load(name):
    return yaml.safe_load((FIXTURES / name).read_text(encoding="utf-8"))


def _candidate_info(resume):
    return resume.get("candidate_info", resume)


def _education_rows(info):
    return info.get("education", [])


def _experience_rows(info):
    return info.get("experience", [])


def _project_rows(info):
    return info.get("projects", [])


def _skills(info):
    return info.get("skills", [])


def _binding(resume):
    return resume.get("jd_binding", {}).get("jd_id") or resume.get("target_jd", "")


def test_all_jds_have_complete_recruiting_fields():
    jds = _load("jds.yaml")["jds"]
    assert len(jds) >= 16

    for jd in jds:
        assert jd.get("id"), jd
        assert jd.get("title"), jd["id"]
        assert jd.get("department"), jd["id"]
        assert jd.get("location"), jd["id"]

        salary = jd.get("salary_range", {})
        assert isinstance(salary.get("min"), int), jd["id"]
        assert isinstance(salary.get("max"), int), jd["id"]
        assert salary["min"] <= salary["max"], jd["id"]

        requirements = jd.get("requirements", {})
        assert requirements.get("education", {}).get("min_degree"), jd["id"]
        assert isinstance(requirements.get("experience_years_min"), int), jd["id"]
        assert requirements.get("must_have_skills"), jd["id"]
        assert "nice_to_have_skills" in requirements, jd["id"]

        assert isinstance(jd.get("description"), str) and jd["description"].strip(), jd["id"]
        assert isinstance(jd.get("benefits"), list) and jd["benefits"], jd["id"]


def test_all_resumes_have_candidate_information_facts():
    resumes = _load("resumes.yaml")["resumes"]
    assert len(resumes) >= 16

    for resume in resumes:
        info = _candidate_info(resume)
        basic = info.get("basic", {})
        assert basic.get("name"), resume["id"]
        assert basic.get("phone"), resume["id"]
        assert basic.get("email"), resume["id"]
        assert basic.get("location"), resume["id"]
        assert basic.get("current_status"), resume["id"]

        intention = info.get("job_intention", {})
        assert intention.get("expected_title"), resume["id"]
        assert intention.get("expected_city"), resume["id"]
        assert intention.get("availability"), resume["id"]

        assert _education_rows(info), resume["id"]
        assert _experience_rows(info) or _project_rows(info), resume["id"]
        assert _skills(info), resume["id"]


def test_resume_education_and_experience_dates_use_month_precision():
    resumes = _load("resumes.yaml")["resumes"]

    for resume in resumes:
        info = _candidate_info(resume)
        for row in _education_rows(info):
            start = str(row.get("start_date") or f'{row.get("start_year", "")}-09')
            end = str(row.get("end_date") or f'{row.get("end_year", "")}-06')
            assert MONTH_RE.match(start), (resume["id"], row)
            assert MONTH_RE.match(end), (resume["id"], row)
        for row in _experience_rows(info):
            assert MONTH_RE.match(str(row.get("start_date", ""))), (resume["id"], row)
            assert MONTH_RE.match(str(row.get("end_date", ""))), (resume["id"], row)


def test_resume_test_metadata_is_not_agent_visible():
    from tools.datastore import CandidateStore

    store = CandidateStore()
    resume = store.get_resume("resume_01")
    rendered = str(resume)

    assert "test_meta" not in rendered
    assert "expected_match_level" not in rendered
    assert "hidden_risks" not in rendered


def test_every_candidate_binding_resolves_to_existing_jd():
    data = _load("resumes.yaml")
    jds = {jd["id"] for jd in _load("jds.yaml")["jds"]}

    for resume in data["resumes"]:
        jd_id = _binding(resume)
        assert jd_id, resume["id"]
        assert jd_id in jds, (resume["id"], jd_id)
