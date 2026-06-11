"""File-backed, per-candidate session store. One directory per session:
  sessions/<cid>/state.json   (atomic writes)
  sessions/<cid>/memory.jsonl (append-only, full retention)
"""
import json
import os
import shutil
from dataclasses import dataclass, field, asdict
from pathlib import Path

DEFAULT_ROOT = Path(__file__).parent.parent.parent / "sessions"
DEFAULT_STAGE = "screen"


@dataclass
class SessionState:
    candidate_id: str
    current_stage: str = DEFAULT_STAGE
    scores: dict = field(default_factory=dict)
    records: dict = field(default_factory=dict)          # interview_id -> record
    resume: dict = field(default_factory=dict)           # {ref, summary}
    pending: str = ""                                    # "" | interview_result | hr_decision
    conversation: list = field(default_factory=list)     # L3: memory.jsonl loaded at startup
    profile: dict = field(default_factory=dict)          # L2: profile.json (name, resume_summary)
    compaction: dict = field(default_factory=lambda: {"summary": "", "offset": 0})
    updated_at: str = ""


class SessionStore:
    def __init__(self, root: Path = DEFAULT_ROOT):
        self.root = Path(root)

    def _dir(self, cid: str) -> Path:
        d = self.root / cid
        d.mkdir(parents=True, exist_ok=True)
        return d

    def load_state(self, cid: str) -> SessionState:
        p = self._dir(cid) / "state.json"
        if not p.exists():
            state = SessionState(candidate_id=cid)
        else:
            with open(p, "r", encoding="utf-8") as f:
                state = SessionState(**json.load(f))
        # L3: Load conversation from memory.jsonl at startup
        state.conversation = self.read_memory(cid)
        # L2: Load candidate profile
        state.profile = self.load_profile(cid)
        return state

    def load_profile(self, cid: str) -> dict:
        p = self._dir(cid) / "profile.json"
        if not p.exists():
            return {}
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)

    def save_profile(self, cid: str, profile: dict) -> None:
        d = self._dir(cid)
        tmp = d / "profile.json.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(profile, f, ensure_ascii=False, indent=2)
        os.replace(tmp, d / "profile.json")

    def save_state(self, state: SessionState) -> None:
        d = self._dir(state.candidate_id)
        tmp = d / "state.json.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(asdict(state), f, ensure_ascii=False, indent=2)
        os.replace(tmp, d / "state.json")   # atomic

    def append_memory(self, cid: str, entry: dict) -> None:
        with open(self._dir(cid) / "memory.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def delete_session(self, cid: str) -> None:
        target = (self.root / cid).resolve()
        root = self.root.resolve()
        if root not in target.parents and target != root:
            raise ValueError(f"Refusing to delete outside session root: {target}")
        if target.exists():
            shutil.rmtree(target)

    def read_memory(self, cid: str, since: int = 0) -> list[dict]:
        p = self._dir(cid) / "memory.jsonl"
        if not p.exists():
            return []
        rows = []
        with open(p, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue   # skip torn/corrupt line (only the tail can be torn)
        return rows[since:]
