"""CandidateStore — dev-phase data source from test bank YAMLs, simulates real API."""
import time
import random
import uuid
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
        self._conversations: dict[str, list[dict]] = {}
        self._stages: dict[str, str] = {}
        self._records: dict[tuple[str, str], InterviewRecord] = {}
        self._scores: dict[str, dict] = {}
        self._reports: dict[tuple[str, str], str] = {}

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
        return {
            "resume_text": f"{c['basic']['name']}的简历",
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

    def send_message(self, cid: str, content: str, role: str | None = None) -> dict:
        if role is not None:
            # Explicit role — just record, no simulated reply / delay.
            self._append_msg(cid, role, content)
            return {"message_id": f"msg_{uuid.uuid4().hex[:8]}", "status": "sent"}
        self._append_msg(cid, "hr", content)
        time.sleep(random.uniform(0.5, 2.0))
        reply = self._generate_reply(cid, content)
        if reply:
            self._append_msg(cid, "candidate", reply)
        return {"message_id": f"msg_{uuid.uuid4().hex[:8]}", "status": "sent"}

    def record_outbound(self, cid: str, content: str) -> dict:
        """Record an outbound HR message (offer/rejection) — no simulated reply, no delay."""
        self._append_msg(cid, "hr", content)
        return {"message_id": f"msg_{uuid.uuid4().hex[:8]}", "status": "sent"}

    def _generate_reply(self, cid: str, hr_msg: str) -> str | None:
        c = self._candidates.get(cid, {})
        if any(kw in hr_msg for kw in ["简历", "发一份", "发来"]):
            if self.has_resume(cid):
                skills = [s["name"] for s in c.get("skills", [])[:5]]
                exp = c.get("experience", [])
                exp_str = f"{exp[0]['company']}做{exp[0]['title']}" if exp else ""
                return f"好的，这是我的简历。我叫{c['basic']['name']}，" \
                       f"之前在{exp_str}，掌握{'、'.join(skills)}等技术"
            return "好的，我稍后整理一下发给你"
        if any(kw in hr_msg for kw in ["薪资", "待遇", "工资"]):
            e = c.get("salary", {})
            return f"我的期望薪资是{e.get('expected_monthly_min', 15000)}-{e.get('expected_monthly_max', 20000)}，可以具体聊聊"
        if any(kw in hr_msg for kw in ["面试", "约", "安排"]):
            return "好的，这个时间我可以，请发面试邀请"
        return "好的，我对这个岗位很感兴趣"

    def _append_msg(self, cid: str, role: str, content: str):
        if cid not in self._conversations:
            self._conversations[cid] = []
        self._conversations[cid].append({
            "role": role, "content": content,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def get_conversation(self, cid: str, limit: int = 20) -> list[dict]:
        return self._conversations.get(cid, [])[-limit:]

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
