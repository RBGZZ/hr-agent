"""Candidate tools — @tool decorator registration."""
from tools import tool
from tools.base import ToolResult
from tools.datastore import get_store


@tool(name="get_candidate_state", description="获取候选人状态", tags=["candidate", "read"])
async def get_candidate_state(candidate_id: str) -> ToolResult:
    store = get_store()
    data = store.get_candidate(candidate_id)
    return ToolResult.ok(data, summary=f"{data.get('name','?')} | stage={data.get('stage','?')}")


@tool(name="get_candidate_resume", description="获取候选人简历", tags=["candidate", "resume", "read"])
async def get_candidate_resume(candidate_id: str) -> ToolResult:
    store = get_store()
    data = store.get_resume(candidate_id)
    p = data.get("parsed", {})
    return ToolResult.ok(data, summary=f"skills={len(p.get('skills',[]))} exp={len(p.get('experience',[]))}")


@tool(name="search_candidates", description="搜索候选人", tags=["candidate", "read"])
async def search_candidates(filters: dict) -> ToolResult:
    store = get_store()
    all_c = store.list_candidates()
    stage = filters.get("stage") if filters else None
    if stage:
        all_c = [c for c in all_c if c["stage"] == stage]
    return ToolResult.ok({"candidates": all_c}, summary=f"{len(all_c)} candidates")


@tool(name="update_candidate_stage", description="更新候选人阶段", tags=["candidate", "write"])
async def update_candidate_stage(candidate_id: str, new_stage: str) -> ToolResult:
    store = get_store()
    store.set_stage(candidate_id, new_stage)
    return ToolResult.ok({"candidate_id": candidate_id, "new_stage": new_stage},
                         summary=f"stage -> {new_stage}")


@tool(name="add_candidate_tag", description="添加标签", tags=["candidate", "write"])
async def add_candidate_tag(candidate_id: str, tag: str) -> ToolResult:
    return ToolResult.ok({"candidate_id": candidate_id, "tag": tag}, summary=f"tagged: {tag}")
