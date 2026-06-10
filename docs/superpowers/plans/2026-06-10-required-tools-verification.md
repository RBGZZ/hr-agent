# Required-Tools Verification Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 finish 前校验当前技能的 required-tools 调用次数，未达标拒绝推进并引导 LLM 重试

**Architecture:** SKILL.md YAML 声明 required-tools（格式 `tool_name` 或 `tool_name:N`），agent_loop.py finish 分支校验（仅 outcome ≠ "stay"），未达标注入 tool-role 错误消息继续循环

**Tech Stack:** Python 3.11+, YAML, OpenAI-compatible function-calling

---

## File Map

```
MODIFY  src/skills/loader.py              ← Skill dataclass + required_tools + parse
MODIFY  src/skills/screen/SKILL.md        ← required-tools: [get_candidate_resume, match_jd]
MODIFY  src/skills/pre_interview/SKILL.md ← required-tools: [schedule_interview]
MODIFY  src/skills/interview/SKILL.md     ← required-tools: [get_candidate_resume, send_message:3, save_score]
MODIFY  src/runtime/agent_loop.py         ← finish 分支校验 required-tools
MODIFY  src/runtime/agent.py              ← 传递 skill.required_tools
MODIFY  tests/test_skill_loader.py        ← 新增 required-tools 解析测试
MODIFY  tests/test_agent_loop.py          ← 新增校验逻辑测试
```

---

### Task 1: Skill 格式扩展 — loader.py + SKILL.md 文件

**Files:**
- Modify: `src/skills/loader.py`
- Modify: `src/skills/screen/SKILL.md`
- Modify: `src/skills/pre_interview/SKILL.md`
- Modify: `src/skills/interview/SKILL.md`
- Test: `tests/test_skill_loader.py`

- [ ] **Step 1.1: 写失败测试 — required-tools 解析**

Add to `tests/test_skill_loader.py`:

```python
def test_parse_skill_with_required_tools(tmp_path):
    d = tmp_path / "interview"; d.mkdir()
    (d / "SKILL.md").write_text(
        "---\nname: interview\ndescription: Agent-led interview.\n"
        "allowed-tools: [send_message, get_candidate_resume, save_score]\n"
        "required-tools: [get_candidate_resume, send_message:3, save_score]\n"
        "---\n# Interview\nbody\n",
        encoding="utf-8")
    sk = parse_skill(d)
    assert sk.name == "interview"
    assert sk.required_tools == {"get_candidate_resume": 1, "send_message": 3, "save_score": 1}


def test_parse_skill_without_required_tools_is_empty(tmp_path):
    d = tmp_path / "decide"; d.mkdir()
    (d / "SKILL.md").write_text(
        "---\nname: decide\ndescription: Decision stage.\n---\n# Decide\nbody\n",
        encoding="utf-8")
    sk = parse_skill(d)
    assert sk.required_tools == {}
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd D:/CC && python -m pytest tests/test_skill_loader.py::test_parse_skill_with_required_tools tests/test_skill_loader.py::test_parse_skill_without_required_tools_is_empty -v
```

Expected: FAIL — `AttributeError: 'Skill' object has no attribute 'required_tools'`

- [ ] **Step 3: 实现 Skill.required_tools + parse**

Edit `src/skills/loader.py`:

Add `required_tools` to Skill dataclass:

```python
@dataclass
class Skill:
    name: str
    description: str
    allowed_tools: list[str] = field(default_factory=list)
    required_tools: dict = field(default_factory=dict)
    body: str = ""
    dir: Path = None
```

Add parsing in `parse_skill()` — insert before the `return Skill(...)` line:

```python
    raw_required = meta.get("required-tools") or []
    required_tools = {}
    for item in raw_required:
        if ":" in item:
            name, count = item.split(":", 1)
            required_tools[name.strip()] = int(count)
        else:
            required_tools[item.strip()] = 1
```

Update the `return Skill(...)` to include `required_tools`:

```python
    return Skill(
        name=name,
        description=meta.get("description", ""),
        allowed_tools=meta.get("allowed-tools") or [],
        required_tools=required_tools,
        body=parts[2].strip(),
        dir=d,
    )
```

- [ ] **Step 4: Run test to verify it passes**

```bash
cd D:/CC && python -m pytest tests/test_skill_loader.py::test_parse_skill_with_required_tools tests/test_skill_loader.py::test_parse_skill_without_required_tools_is_empty -v
```

Expected: 2 PASS

- [ ] **Step 5: 更新三个 SKILL.md 文件的 frontmatter**

Edit `src/skills/screen/SKILL.md` — add after `allowed-tools` line:

```yaml
required-tools: [get_candidate_resume, match_jd]
```

Edit `src/skills/pre_interview/SKILL.md` — add after `allowed-tools` line:

```yaml
required-tools: [schedule_interview]
```

Edit `src/skills/interview/SKILL.md` — add after `allowed-tools` line:

```yaml
required-tools: [get_candidate_resume, send_message:3, save_score]
```

- [ ] **Step 6: 更新 test_real_skills_parse_by_stage 测试断言**

Edit `tests/test_skill_loader.py` — update `test_real_skills_parse_by_stage`:

```python
def test_real_skills_parse_by_stage():
    from skills.loader import default_registry
    reg = default_registry()
    for stage in ("screen", "pre_interview", "interview", "decide"):
        assert reg.for_stage(stage).name == stage
    assert reg.for_stage("screen").allowed_tools == ["send_message", "get_candidate_resume", "match_jd"]
    assert reg.for_stage("screen").required_tools == {"get_candidate_resume": 1, "match_jd": 1}
    assert reg.for_stage("pre_interview").allowed_tools == ["send_message", "schedule_interview", "get_conversation_history"]
    assert reg.for_stage("pre_interview").required_tools == {"schedule_interview": 1}
    assert reg.for_stage("interview").allowed_tools == ["send_message", "get_candidate_resume", "save_score"]
    assert reg.for_stage("interview").required_tools == {"get_candidate_resume": 1, "send_message": 3, "save_score": 1}
    assert reg.for_stage("decide").allowed_tools == []
    assert reg.for_stage("decide").required_tools == {}
```

- [ ] **Step 7: Run all skill loader tests**

```bash
cd D:/CC && python -m pytest tests/test_skill_loader.py -v
```

Expected: 7 PASS

- [ ] **Step 8: Commit**

```bash
git add src/skills/loader.py src/skills/screen/SKILL.md src/skills/pre_interview/SKILL.md src/skills/interview/SKILL.md tests/test_skill_loader.py
git commit -m "feat: add required-tools field to Skill — parse from YAML with count support"
```

---

### Task 2: agent_loop 校验逻辑 — finish 前检查 required-tools

**Files:**
- Modify: `src/runtime/agent_loop.py`
- Modify: `src/runtime/agent.py:46`
- Test: `tests/test_agent_loop.py`

- [ ] **Step 2.1: 写失败测试 — required-tools 未达标拒绝 finish**

Add to `tests/test_agent_loop.py`:

```python
@pytest.mark.asyncio
async def test_required_tools_blocks_finish_when_not_met():
    """finish(pass) should be rejected if required tools not called enough times."""
    skill = Skill(
        name="screen", description="",
        allowed_tools=["match_jd", "send_message"],
        required_tools={"match_jd": 1, "send_message": 1},
        body="screen")
    provider = ScriptedProvider([
        {"type": "tool_call", "name": "match_jd", "arguments": {}},
        {"type": "finish", "outcome": "pass", "reply": "ok", "audience": "candidate"},
    ])
    reg = FakeRegistry()
    result = await run_skill(skill, ctx={}, provider=provider, registry=reg)
    # send_message was required but not called — finish should be rejected,
    # and the loop should continue (script exhausted = stay fallback)
    assert reg.calls == ["match_jd"]  # only match_jd executed
    assert result["outcome"] == "stay"  # blocked from passing


@pytest.mark.asyncio
async def test_stay_bypasses_required_tools_check():
    """finish(stay) should NOT check required-tools."""
    skill = Skill(
        name="communicate", description="",
        allowed_tools=["send_message"],
        required_tools={"match_jd": 1},  # match_jd not even allowed
        body="communicate")
    provider = ScriptedProvider([
        {"type": "tool_call", "name": "send_message", "arguments": {}},
        {"type": "finish", "outcome": "stay", "reply": "hi", "audience": "candidate"},
    ])
    reg = FakeRegistry()
    result = await run_skill(skill, ctx={}, provider=provider, registry=reg)
    assert reg.calls == ["send_message"]
    assert result["outcome"] == "stay"  # stay always passes


@pytest.mark.asyncio
async def test_required_tools_allows_finish_when_met():
    """finish(pass) should succeed when all required tools are called."""
    skill = Skill(
        name="screen", description="",
        allowed_tools=["match_jd"],
        required_tools={"match_jd": 1},
        body="screen")
    provider = ScriptedProvider([
        {"type": "tool_call", "name": "match_jd", "arguments": {}},
        {"type": "finish", "outcome": "pass", "reply": "ok", "audience": "candidate"},
    ])
    reg = FakeRegistry()
    result = await run_skill(skill, ctx={}, provider=provider, registry=reg)
    assert reg.calls == ["match_jd"]
    assert result["outcome"] == "pass"
```

- [ ] **Step 2.2: Run tests to verify they fail**

```bash
cd D:/CC && python -m pytest tests/test_agent_loop.py::test_required_tools_blocks_finish_when_not_met tests/test_agent_loop.py::test_stay_bypasses_required_tools_check tests/test_agent_loop.py::test_required_tools_allows_finish_when_met -v
```

Expected: FAIL — finish proceeds without checking required-tools

- [ ] **Step 2.3: 实现 required-tools 校验逻辑**

Edit `src/runtime/agent_loop.py:7` — add `required_tools` param:

```python
async def run_skill(skill, ctx, provider, registry, max_iters: int = 10, allowed_tools=None, required_tools=None) -> dict:
    messages = [{"role": "system", "content": skill.body}]
    if ctx:
        messages.append({"role": "user", "content": str(ctx)})
    allowed = set(allowed_tools if allowed_tools is not None else skill.allowed_tools)
    tool_calls: list[dict] = []
    required = required_tools if required_tools is not None else getattr(skill, "required_tools", {})
```

Edit the `finish` branch (around line 53) — add required-tools check before returning:

```python
        if atype == "finish":
            outcome = action.get("outcome", "stay")
            # Required-tools check: only for non-stay outcomes
            if outcome != "stay" and required:
                counts = {}
                for tc in tool_calls:
                    n = tc.get("name", "") if isinstance(tc, dict) else tc
                    counts[n] = counts.get(n, 0) + 1
                missing = []
                for tool_name, min_count in required.items():
                    if counts.get(tool_name, 0) < min_count:
                        need = min_count - counts.get(tool_name, 0)
                        missing.append(f"{tool_name}（还需 {need} 次）")
                if missing:
                    messages.append({
                        "role": "tool",
                        "tool_call_id": "",
                        "content": f"错误：必须先调用以下工具才能 finish({outcome})：{'、'.join(missing)}。请继续调用未完成的工具。",
                    })
                    continue
            return {"reply": action.get("reply", ""),
                    "outcome": outcome,
                    "audience": action.get("audience", "candidate"),
                    "state_updates": action.get("state_updates", {}),
                    "tool_calls": tool_calls}
```

- [ ] **Step 2.4: 修改 agent.py 传递 required_tools**

Edit `src/runtime/agent.py:46`:

```python
result = await run_skill(skill, ctx, self.provider, self.tools, allowed_tools=turn_tools, required_tools=skill.required_tools)
```

- [ ] **Step 2.5: Run tests to verify they pass**

```bash
cd D:/CC && python -m pytest tests/test_agent_loop.py -v
```

Expected: 5 PASS (existing 2 + new 3)

- [ ] **Step 2.6: Commit**

```bash
git add src/runtime/agent_loop.py src/runtime/agent.py tests/test_agent_loop.py
git commit -m "feat: enforce required-tools before non-stay finish — reject and retry"
```

---

### Task 3: 全量验证与清理

- [ ] **Step 3.1: Run full test suite**

```bash
cd D:/CC && python -m pytest -m "not slow and not requires_api_key" -q
```

Expected: all tests PASS

- [ ] **Step 3.2: Clean and restart server**

```bash
rm -rf D:/CC/sessions/*
cd D:/CC/src && python -m web.server
```

- [ ] **Step 3.3: Manual smoke test**

1. Open `http://localhost:8080`
2. Select resume_01 → send "这是我的简历"
3. Verify: Agent calls `get_candidate_resume` + `match_jd` before finishing
4. Verify: pre_interview calls `schedule_interview`
5. Verify: interview calls `send_message` ≥3 times + `save_score`

- [ ] **Step 3.4: Final commit**

```bash
git add -A && git commit -m "chore: clean sessions, full test verification"
```
