"""候选人操作 MCP 工具 (Mock 实现)."""

MOCK_CANDIDATES = {
    "c001": {
        "candidate_id": "c001",
        "name": "张三",
        "stage": "screening",
        "tags": ["java", "高级"],
        "stage_history": [
            {"stage": "new_greeting", "entered_at": "2026-05-20T10:00", "exited_at": "2026-05-21T14:00"},
            {"stage": "communicating", "entered_at": "2026-05-21T14:00", "exited_at": "2026-05-25T09:00"},
            {"stage": "resume_sent", "entered_at": "2026-05-25T09:00", "exited_at": "2026-05-26T11:00"},
            {"stage": "screening", "entered_at": "2026-05-26T11:00", "exited_at": None},
        ],
    },
    "c002": {
        "candidate_id": "c002",
        "name": "李四",
        "stage": "communicating",
        "tags": ["python"],
        "stage_history": [
            {"stage": "new_greeting", "entered_at": "2026-06-01T09:00", "exited_at": "2026-06-01T16:00"},
            {"stage": "communicating", "entered_at": "2026-06-01T16:00", "exited_at": None},
        ],
    },
}

MOCK_RESUMES = {
    "c001": {
        "resume_text": "张三，5年Java开发经验，曾就职于阿里巴巴...",
        "parsed": {
            "education": [{"school": "清华大学", "degree": "硕士", "major": "计算机科学"}],
            "experience": [
                {"company": "阿里巴巴", "title": "高级Java工程师", "years": "2019-2024"},
                {"company": "美团", "title": "Java工程师", "years": "2016-2019"},
            ],
            "skills": ["Java", "Spring Boot", "MySQL", "Redis", "Kafka"],
        },
    },
    "c002": {
        "resume_text": "李四，3年Python经验，擅长Django和FastAPI...",
        "parsed": {
            "education": [{"school": "北京大学", "degree": "本科", "major": "软件工程"}],
            "experience": [
                {"company": "字节跳动", "title": "Python后端工程师", "years": "2023-2026"},
            ],
            "skills": ["Python", "Django", "FastAPI", "PostgreSQL"],
        },
    },
}


def get_candidate_state(candidate_id: str) -> dict:
    if candidate_id in MOCK_CANDIDATES:
        return dict(MOCK_CANDIDATES[candidate_id])
    return {
        "candidate_id": candidate_id,
        "name": f"候选人{candidate_id}",
        "stage": "new_greeting",
        "tags": [],
        "stage_history": [],
    }


def search_candidates(filters: dict) -> list[dict]:
    stage = filters.get("stage")
    if stage:
        return [c for c in MOCK_CANDIDATES.values() if c["stage"] == stage]
    return list(MOCK_CANDIDATES.values())


def update_candidate_stage(candidate_id: str, new_stage: str) -> dict:
    candidate = MOCK_CANDIDATES.get(candidate_id, MOCK_CANDIDATES["c001"])
    old_stage = candidate["stage"]
    candidate["stage"] = new_stage
    return {"success": True, "old_stage": old_stage, "new_stage": new_stage}


def add_candidate_tag(candidate_id: str, tag: str) -> dict:
    candidate = MOCK_CANDIDATES.get(candidate_id, MOCK_CANDIDATES["c001"])
    if tag not in candidate["tags"]:
        candidate["tags"].append(tag)
    return {"success": True, "tags": list(candidate["tags"])}


def get_candidate_resume(candidate_id: str) -> dict:
    if candidate_id in MOCK_RESUMES:
        return dict(MOCK_RESUMES[candidate_id])
    return {
        "resume_text": f"候选人{candidate_id}的简历内容...",
        "parsed": {"education": [], "experience": [], "skills": []},
    }
