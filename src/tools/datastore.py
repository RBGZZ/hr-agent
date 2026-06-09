"""CandidateStore — dev-phase data source from test bank YAMLs, simulates real API."""
import time
import random
import uuid
from datetime import datetime, timezone
from pathlib import Path
import yaml

FIXTURES = Path(__file__).parent.parent.parent / "tests" / "test_data" / "fixtures"


class CandidateStore:
    def __init__(self):
        with open(FIXTURES / "resumes.yaml", "r", encoding="utf-8") as f:
            self._candidates = {r["id"]: r for r in yaml.safe_load(f)["resumes"]}
        with open(FIXTURES / "jds.yaml", "r", encoding="utf-8") as f:
            self._jds = {j["id"]: j for j in yaml.safe_load(f)["jds"]}
        self._conversations: dict[str, list[dict]] = {}
        self._stages: dict[str, str] = {}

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

    def send_message(self, cid: str, content: str) -> dict:
        self._append_msg(cid, "hr", content)
        time.sleep(random.uniform(0.5, 2.0))
        reply = self._generate_reply(cid, content)
        if reply:
            self._append_msg(cid, "candidate", reply)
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


_store: CandidateStore | None = None


def get_store() -> CandidateStore:
    global _store
    if _store is None:
        _store = CandidateStore()
    return _store
