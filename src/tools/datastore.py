"""CandidateStore — dev-phase data source from test bank YAMLs, simulates real API."""
from datetime import datetime, timezone
from pathlib import Path
import yaml
from dataclasses import dataclass, field
from typing import Protocol, Optional

FIXTURES = Path(__file__).parent.parent.parent / "tests" / "test_data" / "fixtures"


@dataclass
class InterviewRecord:
    candidate_id: str
    interview_id: str
    interview_type: str            # "tech" | "hr"
    transcript: list[dict] = field(default_factory=list)
    feedback: dict = field(default_factory=dict)
    ratings: dict = field(default_factory=dict)

    def has_content(self) -> bool:
        return bool(self.transcript or self.feedback)

    def to_dict(self) -> dict:
        return {
            "candidate_id": self.candidate_id, "interview_id": self.interview_id,
            "interview_type": self.interview_type, "transcript": self.transcript,
            "feedback": self.feedback, "ratings": self.ratings,
        }


class Store(Protocol):
    """Source-of-truth contract — in-memory now, swappable for a DB later."""
    def get_stage(self, cid: str) -> str: ...
    def set_stage(self, cid: str, stage: str) -> None: ...
    def save_interview_record(self, rec: "InterviewRecord") -> None: ...
    def get_interview_record(self, cid: str, iid: str) -> Optional["InterviewRecord"]: ...
    def save_score(self, cid: str, round_key: str, score: dict) -> None: ...
    def get_scores(self, cid: str) -> dict: ...
    def save_report(self, cid: str, round_key: str, report: str) -> None: ...
    def get_report(self, cid: str, round_key: str) -> str: ...


class CandidateStore:
    def __init__(self):
        with open(FIXTURES / "resumes.yaml", "r", encoding="utf-8") as f:
            self._candidates = {r["id"]: r for r in yaml.safe_load(f)["resumes"]}
        with open(FIXTURES / "jds.yaml", "r", encoding="utf-8") as f:
            self._jds = {j["id"]: j for j in yaml.safe_load(f)["jds"]}
        self._stages: dict[str, str] = {}
        self._records: dict[tuple[str, str], InterviewRecord] = {}
        self._scores: dict[str, dict] = {}
        self._reports: dict[tuple[str, str], str] = {}

    def get_target_jd(self, cid: str) -> dict:
        """Return the target JD for a candidate from their resume's target_jd field."""
        c = self._candidates.get(cid)
        if not c:
            return {}
        jd_id = c.get("target_jd", "")
        if not jd_id:
            return {}
        jd = self._jds.get(jd_id, {})
        return {
            "id": jd_id,
            "title": jd.get("title", ""),
            "department": jd.get("department", ""),
            "salary_range": jd.get("salary_range", {}),
        }

    def get_candidate(self, cid: str) -> dict:
        c = self._candidates.get(cid, {})
        return {
            "candidate_id": cid,
            "name": c.get("basic", {}).get("name", f"候选人{cid}"),
            "stage": self._stages.get(cid, "new_greeting"),
            "tags": [],
        }

    def get_resume(self, cid: str) -> dict:
        c = self._candidates.get(cid)
        if not c:
            return {"resume_text": "", "parsed": {"education": [], "experience": [], "skills": []}}
        # Build a descriptive resume_text so the LLM sees content immediately
        name = c["basic"]["name"]
        edu = c.get("education", [])
        exp = c.get("experience", [])
        skills = c.get("skills", [])
        edu_str = ", ".join(f'{e.get("school","")}{e.get("degree","")}{e.get("major","")}' for e in edu[:1])
        exp_str = ", ".join(f'{e.get("company","")}{e.get("title","")}' for e in exp[:2])
        skill_str = "、".join(s.get("name", "") for s in skills[:5])
        resume_text = f"{name}：{edu_str}。{exp_str}。技能：{skill_str}"
        if not edu_str and not exp_str:
            resume_text = f"{name}的简历"
        return {
            "resume_text": resume_text,
            "parsed": {
                "education": c.get("education", []),
                "experience": c.get("experience", []),
                "skills": c.get("skills", []),
                "projects": c.get("projects", []),
                "certifications": c.get("certifications", []),
            },
        }

    def has_resume(self, cid: str) -> bool:
        c = self._candidates.get(cid)
        return bool(c and len(c.get("skills", [])) > 0)

    def get_jd(self, jd_id: str) -> dict:
        return self._jds.get(jd_id, {})

    def list_candidates(self) -> list[dict]:
        return [{"id": rid, "name": c["basic"]["name"],
                 "profile": c.get("profile", ""),
                 "skills": [s["name"] for s in c.get("skills", [])[:5]],
                 "stage": self._stages.get(rid, "new_greeting"),
                 "has_resume": self.has_resume(rid)}
                for rid, c in self._candidates.items()]

    def list_jds(self) -> list[dict]:
        return [{"id": jid, "title": j["title"],
                 "department": j.get("department", ""),
                 "salary_range": j.get("salary_range", {})}
                for jid, j in self._jds.items()]

    def set_stage(self, cid: str, stage: str):
        self._stages[cid] = stage

    def get_stage(self, cid: str) -> str:
        return self._stages.get(cid, "new_greeting")

    def save_interview_record(self, rec: InterviewRecord) -> None:
        self._records[(rec.candidate_id, rec.interview_id)] = rec

    def get_interview_record(self, cid: str, iid: str):
        return self._records.get((cid, iid))

    def save_score(self, cid: str, round_key: str, score: dict) -> None:
        self._scores.setdefault(cid, {})[round_key] = score

    def get_scores(self, cid: str) -> dict:
        return self._scores.get(cid, {})

    def save_report(self, cid: str, round_key: str, report: str) -> None:
        self._reports[(cid, round_key)] = report

    def get_report(self, cid: str, round_key: str) -> str:
        return self._reports.get((cid, round_key), "")


_store: CandidateStore | None = None


def get_store() -> CandidateStore:
    global _store
    if _store is None:
        _store = CandidateStore()
    return _store
