"""Agent persistent backup - stores platform data tool responses."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path


TOOL_BACKUP_MAP = {
    "get_candidate_state": "candidate_profile.json",
    "get_candidate_resume": "resume.json",
    "get_conversation_history": "conversation_history.json",
    "match_jd": "match.json",
    "get_target_jd": "jd.json",
    "get_interview_feedback": "interview_records.json",
}
SESSION_ROOT = Path(__file__).parent.parent.parent / "sessions"


class BackupStore:
    def __init__(self, root=None):
        self.root = Path(root) if root is not None else SESSION_ROOT

    def _backup_dir(self, cid):
        directory = self.root / cid / "backup"
        directory.mkdir(parents=True, exist_ok=True)
        return directory

    def write(self, cid, tool_name, data):
        filename = TOOL_BACKUP_MAP.get(tool_name)
        if not cid or not filename:
            return

        path = self._backup_dir(cid) / filename
        entry = {
            "backed_up_at": datetime.now(timezone.utc).isoformat(),
            "source": "platform",
            "tool_name": tool_name,
            "data": data,
        }
        temp_path = str(path) + ".tmp"
        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(entry, file, ensure_ascii=False, indent=2)
        os.replace(temp_path, path)
