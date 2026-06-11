"""Bind local JD fixture context into session profile and memory."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone

from runtime.agent import Event
from runtime.session_store import SessionState, SessionStore
from tools.datastore import get_store


def _event_jd_id(event: Event) -> str:
    payload = event.payload or {}
    return payload.get("jd_id", "")


def _must_skill_names(jd: dict) -> str:
    skills = jd.get("requirements", {}).get("must_have_skills", [])
    names = []
    for skill in skills:
        if isinstance(skill, dict):
            names.append(skill.get("name", ""))
        else:
            names.append(str(skill))
    return "、".join(name for name in names if name)


def _jd_summary(jd: dict) -> str:
    salary = jd.get("salary_range", {})
    salary_text = ""
    if salary:
        salary_text = f"{salary.get('min', '?')}-{salary.get('max', '?')}"
    return (
        f"本会话绑定JD：{jd.get('title', '')}，"
        f"{jd.get('location', '')}，"
        f"{salary_text}，"
        f"核心要求：{_must_skill_names(jd)}"
    ).strip("，")


def _memory_entry(state: SessionState, jd: dict) -> dict:
    return {
        "role": "system",
        "type": "jd_context",
        "stage": state.current_stage,
        "content": _jd_summary(jd),
        "jd": deepcopy(jd),
        "ts": datetime.now(timezone.utc).isoformat(),
    }


def ensure_jd_context(state: SessionState, event: Event, store: SessionStore) -> bool:
    """Ensure state.profile['jd'] contains the full local JD for event.payload.jd_id.

    Returns True when a new memory jd_context entry was appended.
    """
    jd_id = _event_jd_id(event)
    if not jd_id:
        return False

    current_id = state.profile.get("jd", {}).get("id", "")
    jd = deepcopy(get_store().get_jd(jd_id))
    if not jd:
        raise ValueError(f"Unknown jd_id: {jd_id}")
    jd["id"] = jd_id

    changed = current_id != jd_id
    state.profile["jd"] = jd
    store.save_profile(state.candidate_id, state.profile)

    if changed:
        entry = _memory_entry(state, jd)
        store.append_memory(state.candidate_id, entry)
        state.conversation.append(entry)

    return changed
