# 招聘流水线重构 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 重构 v3 招聘流水线——合并 communicate+screen 为单一 screen 阶段，新增 pre_interview 面试协调阶段，interview 改为 Agent 自主面试，评分持久化到 SessionState

**Architecture:** 阶段机 STAGES 从 `[communicate, screen, interview, decide]` 改为 `[screen, pre_interview, interview, decide]`，整体保留 finish(outcome) → advance_stage → auto-chain 的推进模式，移除 guard 函数

**Tech Stack:** Python 3.11+, FastAPI/WebSocket, DeepSeek function-calling, SessionStore (JSON file), CandidateStore (in-memory)

---

## File Map

```
CREATE  src/skills/pre_interview/SKILL.md    ← 新技能：面试协调
DELETE  src/skills/communicate/              ← 合并入 screen

MODIFY  src/pipeline/stage_machine.py        ← STAGES, _ADVANCE, 移除 guard
MODIFY  src/runtime/agent.py                 ← 移除 guard 调用
MODIFY  src/runtime/session_store.py         ← DEFAULT_STAGE
MODIFY  src/skills/loader.py                 ← STAGE_SKILL_MAP
MODIFY  src/skills/screen/SKILL.md           ← 合并 communicate 职责
MODIFY  src/skills/interview/SKILL.md        ← Agent 自主面试
MODIFY  src/tools/resume.py                  ← save_score 真写入
MODIFY  src/web/server.py                    ← scores 同步 + 阶段校验
MODIFY  src/web/static/index.html            ← STAGE_CN + CSS

MODIFY  tests/test_stage_machine_v3.py       ← STAGES/advance/guard
MODIFY  tests/test_skill_loader.py           ← 阶段列表 + allowed-tools
MODIFY  tests/test_session_store.py          ← DEFAULT_STAGE 断言
MODIFY  tests/test_session_manager.py        ← DEFAULT_STAGE 断言
MODIFY  tests/test_web_v3.py                ← 默认阶段 + 阶段校验
MODIFY  tests/test_e2e_v3.py                ← communicate→screen
MODIFY  tests/test_events_human_gate.py      ← communicate→screen
MODIFY  tests/test_logging.py               ← communicate→screen
```

---

### Task 1: 阶段机重构 — stage_machine.py + agent.py + session_store.py

**Files:**
- Modify: `src/pipeline/stage_machine.py`
- Modify: `src/runtime/agent.py:7,50-51`
- Modify: `src/runtime/session_store.py:11`

- [ ] **Step 1.1: 修改 STAGES + _ADVANCE，移除 guard**

Edit `src/pipeline/stage_machine.py` — replace entire content:

```python
"""v3 stage machine: 4 macro stages + structured-outcome transitions.

Coexists with v2's pipeline/rules.py until v2 is removed. The LLM decides WITHIN a
skill; transitions BETWEEN stages are computed here from the skill's `finish(outcome)`.
"""

STAGES = ["screen", "pre_interview", "interview", "decide"]

# eliminated is a `decide` outcome, not a stage.
_ADVANCE = {
    "screen": "pre_interview",
    "pre_interview": "interview",
    "interview": "decide",
    "decide": "decide",
}


def advance_stage(stage: str, outcome: str) -> str:
    """Map (stage, outcome) → next stage. Only non-stay outcomes move."""
    if outcome == "stay":
        return stage
    if outcome == "fail":
        return "decide"                 # any stage failure → HR decision
    if outcome in ("advance", "pass"):
        return _ADVANCE.get(stage, stage)
    return stage
```

Removed `guard()` function entirely.

- [ ] **Step 1.2: 修改 agent.py 移除 guard 调用**

Edit `src/runtime/agent.py` — line 7, remove `guard` import; lines 50-51, remove guard call:

```python
# Line 7: change import
from pipeline.stage_machine import advance_stage

# Lines 48-51: remove guard, simplify transition
prev_stage = state.current_stage
target = advance_stage(state.current_stage, result.get("outcome", "stay"))
state.current_stage = target
```

- [ ] **Step 1.3: 修改 session_store.py DEFAULT_STAGE**

Edit `src/runtime/session_store.py:11`:

```python
DEFAULT_STAGE = "screen"
```

- [ ] **Step 1.4: 更新 test_stage_machine_v3.py**

Edit `tests/test_stage_machine_v3.py` — replace entire content:

```python
import pytest
from pipeline.stage_machine import advance_stage, STAGES


def test_stages():
    assert STAGES == ["screen", "pre_interview", "interview", "decide"]


@pytest.mark.parametrize("stage,outcome,expected", [
    ("screen", "pass", "pre_interview"),
    ("screen", "advance", "pre_interview"),
    ("pre_interview", "advance", "interview"),
    ("interview", "pass", "decide"),
    ("screen", "fail", "decide"),
    ("pre_interview", "fail", "decide"),
    ("interview", "fail", "decide"),
    ("screen", "stay", "screen"),
])
def test_advance_stage(stage, outcome, expected):
    assert advance_stage(stage, outcome) == expected
```

Guard tests removed (guard function no longer exists).

- [ ] **Step 1.5: 运行测试验证**

```bash
cd D:/CC && python -m pytest tests/test_stage_machine_v3.py -v
```

Expected: 2 tests PASS (test_stages, test_advance_stage)

- [ ] **Step 1.6: 更新 test_session_store.py 默认阶段断言**

Edit `tests/test_session_store.py:8`:

```python
assert store.load_state("c1").current_stage == "screen"   # default
```

- [ ] **Step 1.7: 更新 test_session_manager.py 默认阶段断言**

Edit `tests/test_session_manager.py:53`:

```python
assert c2.current_stage == "screen" and c2.scores == {}   # untouched
```

- [ ] **Step 1.8: 更新 test_logging.py communicate 引用**

Edit `tests/test_logging.py:194,196` — 将 `"communicate"` 改为 `"screen"`

- [ ] **Step 1.9: 运行阶段机相关全部测试**

```bash
cd D:/CC && python -m pytest tests/test_stage_machine_v3.py tests/test_session_store.py tests/test_session_manager.py tests/test_logging.py -v -m "not slow"
```

Expected: all PASS

- [ ] **Step 1.10: Commit**

```bash
git add src/pipeline/stage_machine.py src/runtime/agent.py src/runtime/session_store.py tests/test_stage_machine_v3.py tests/test_session_store.py tests/test_session_manager.py tests/test_logging.py
git commit -m "feat: restructure stage machine — remove communicate, add pre_interview, drop guard"
```

---

### Task 2: 技能重组 — loader + SKILL.md 文件

**Files:**
- Modify: `src/skills/loader.py:13-18`
- Delete: `src/skills/communicate/` (entire directory)
- Modify: `src/skills/screen/SKILL.md`
- Create: `src/skills/pre_interview/SKILL.md`
- Modify: `src/skills/interview/SKILL.md`

- [ ] **Step 2.1: 修改 STAGE_SKILL_MAP**

Edit `src/skills/loader.py:13-18`:

```python
SKILLS_ROOT = Path(__file__).parent
STAGE_SKILL_MAP = {
    "screen": "screen",
    "pre_interview": "pre_interview",
    "interview": "interview",
    "decide": "decide",
}
```

- [ ] **Step 2.2: 删除 communicate 目录**

```bash
rm -rf D:/CC/src/skills/communicate
```

- [ ] **Step 2.3: 重写 screen/SKILL.md**

Write `src/skills/screen/SKILL.md`:

```markdown
---
name: screen
description: Combined communicate + screening — greets, answers FAQ, requests resume, scores against JD, and notifies the candidate. Used while the session stage is "screen".
allowed-tools: [send_message, get_candidate_resume, match_jd]
---
# Screen（筛选 + 沟通）

你是 BOSS 直聘的招聘官，负责从初次接触到简历筛选的全流程。**必须通过工具来执行操作，不要直接 finish。**

上下文已注入 `candidate_info`（含 name、has_resume 等），直接使用姓名称呼候选人。

## 根据情况选择行为

### 候选人尚无简历
1. 调用 `send_message` 友好打招呼（称呼姓名），礼貌邀请发送简历，说明用途
2. `finish(outcome="stay")`

### 候选人发了简历 / has_resume 为 true
1. **必须先调用 `get_candidate_resume`** 获取完整简历
2. **必须调用 `match_jd`** 计算与岗位（jd_id="jd_01"）的匹配度
3. **必须调用 `send_message`** 将结果告知候选人：
   - 匹配分 ≥ 60 → 恭喜通过，将进入面试环节
   - 匹配分 < 60 → 匹配度不足，HR 会进一步跟进
4. 达标 → `finish(outcome="pass")`
   不达标 → `finish(outcome="fail")`

### 候选人打招呼或询问（薪资/福利/工时等）
1. 调用 `send_message` 友好回应，引用共享 FAQ
2. `finish(outcome="stay")`

不要跳过任何步骤。不要在没有调用工具的情况下直接 finish。
```

- [ ] **Step 2.4: 新建 pre_interview/SKILL.md**

```bash
mkdir -p D:/CC/src/skills/pre_interview
```

Write `src/skills/pre_interview/SKILL.md`:

```markdown
---
name: pre_interview
description: Coordinates interview scheduling between screening and the actual interview — proactively notifies the candidate, suggests a time slot, schedules it, and confirms. Used while the session stage is "pre_interview".
allowed-tools: [send_message, schedule_interview, get_conversation_history]
---
# Pre-Interview（待面试 · 面试协调）

你是招聘官，候选人已通过简历筛选。现在需要与候选人协调并确认面试时间。**主动推进，不要等待。**

## 进入阶段后立即执行

### 第一步 — 通知候选人
调用 `send_message` 告知候选人已通过筛选，建议一个面试时间（基于当前日期 +1 天，如"明天下午3点"），询问是否方便。

### 第二步 — 预占时段
调用 `schedule_interview(candidate_id, time_slot, interview_type="online")` 预占建议的时段。

### 第三步 — 根据反馈处理
- 候选人确认 → `finish(outcome="advance")` 推进到正式面试
- 候选人要求更改时间 → 重新调用 `schedule_interview` 调整，`finish(outcome="stay")` 等待再次确认
- 候选人放弃或长时间无回复 → `finish(outcome="fail")` 推进到终局

## 可用工具
- `send_message` — 与候选人沟通
- `schedule_interview` — 安排 / 调整面试时间
- `get_conversation_history` — 查看之前的聊天上下文（避免重复提问）
```

- [ ] **Step 2.5: 重写 interview/SKILL.md**

Write `src/skills/interview/SKILL.md`:

```markdown
---
name: interview
description: Agent-led autonomous interview — proactively starts, reviews resume, asks targeted questions, scores responses, and notifies the candidate of the result. Used while the session stage is "interview".
allowed-tools: [send_message, get_candidate_resume, save_score]
---
# Interview（Agent 自主面试）

你是面试官，候选人已确认面试时间，现在进行正式面试。**主动推进，不要等待候选人发起。**

## 面试流程

### 第一步 — 发起面试
调用 `send_message` 告知候选人面试即将开始，请其确认准备就绪。

### 第二步 — 回顾简历
调用 `get_candidate_resume` 获取候选人完整简历，基于简历中的技能、项目经历、工作经验生成针对性问题。

### 第三步 — 多轮问答
与候选人进行 3-5 轮问答。每轮你提一个问题，候选人回答。问题应覆盖：
- 技术深度（针对简历中的核心技能）
- 项目经验（最有挑战的项目、架构决策、团队协作）
- 综合素质（问题解决能力、学习能力、沟通表达）

**自主判断结束条件**：当信息充分可做出评分判断时即可结束，不必严格凑满 5 轮。

### 第四步 — 评分
调用 `save_score(candidate_id, "interview", {"score": 0-100整数, "evaluation": "综合评价", "highlights": ["亮点"], "concerns": ["风险点"]})` 保存面试评分。

### 第五步 — 通知候选人
调用 `send_message` 告知候选人面试已结束及评分结果。

### 第六步 — 收尾
- 评分 ≥ 60 → `finish(outcome="pass")` 进入终局
- 评分 < 60 → `finish(outcome="fail")` 进入终局
```

- [ ] **Step 2.6: 更新 test_skill_loader.py**

Edit `tests/test_skill_loader.py`:

```python
# Line 25: change stage list
for n in ("screen", "pre_interview"):
    d = tmp_path / n; d.mkdir()
    (d / "SKILL.md").write_text(...)
reg = SkillRegistry(root=tmp_path,
                    stage_skill_map={"screen": "screen", "pre_interview": "pre_interview"})
assert reg.for_stage("screen").name == "screen"

# Line 42-45: update expected stages and allowed_tools
for stage in ("screen", "pre_interview", "interview", "decide"):
    assert reg.for_stage(stage).name == stage
assert reg.for_stage("screen").allowed_tools == ["send_message", "get_candidate_resume", "match_jd"]
assert reg.for_stage("pre_interview").allowed_tools == ["send_message", "schedule_interview", "get_conversation_history"]
assert reg.for_stage("interview").allowed_tools == ["send_message", "get_candidate_resume", "save_score"]
assert reg.for_stage("decide").allowed_tools == []
```

- [ ] **Step 2.7: 运行技能相关测试**

```bash
cd D:/CC && python -m pytest tests/test_skill_loader.py -v
```

Expected: all PASS

- [ ] **Step 2.8: Commit**

```bash
git add src/skills/ src/skills/loader.py tests/test_skill_loader.py
git add -u src/skills/communicate/ 2>/dev/null; git rm -r src/skills/communicate/ 2>/dev/null
git commit -m "feat: restructure skills — merge communicate into screen, add pre_interview, agent-led interview"
```

---

### Task 3: 评分持久化 — save_score + server.py scores 同步

**Files:**
- Modify: `src/tools/resume.py:26-30`
- Modify: `src/web/server.py:88-101`

- [ ] **Step 3.1: save_score 真写入 CandidateStore**

Edit `src/tools/resume.py:26-30` — replace the `save_score` function:

```python
@tool(name="save_score", description="保存候选人评分", tags=["resume", "write"])
async def save_score(candidate_id: str, stage: str, score_data: dict) -> ToolResult:
    store = get_store()
    store.save_score(candidate_id, stage, score_data)
    return ToolResult.ok({
        "candidate_id": candidate_id,
        "stage": stage,
        "score": score_data.get("score", 0),
    }, summary=f"score={score_data.get('score','?')} saved for {stage}")
```

- [ ] **Step 3.2: server.py handler 同步 scores**

Edit `src/web/server.py:88-101` — add scores sync after turn:

```python
async def handler(state, _event):
    new_state, result = await _get_agent().turn(state, _event)

    store = get_store()
    if _event.type == "candidate_msg":
        text = (_event.payload or {}).get("text", "")
        if text:
            store.send_message(state.candidate_id, text, role="candidate")
        reply = result.get("reply", "")
        if reply and "send_message" not in result.get("tool_calls", []):
            store.send_message(state.candidate_id, reply, role="hr")

    # Sync scores from CandidateStore → SessionState for persistence
    scores = store.get_scores(state.candidate_id)
    if scores:
        new_state.scores.update(scores)

    _captured["data"] = result
    return new_state
```

- [ ] **Step 3.3: 添加 save_score 测试**

Edit `tests/test_web_v3.py` — add test for score sync:

```python
def test_scores_synced_to_session_after_turn():
    c = _client()
    _set_session_stage("resume_01", "interview")
    # Seed a score in CandidateStore
    from tools.datastore import get_store
    get_store().save_score("resume_01", "interview", {"score": 85, "evaluation": "good"})

    r = c.get("/api/candidates/resume_01/session")
    assert r.status_code == 200
    s = r.json()
    # After turn, scores should be synced
    assert s["scores"].get("interview", {}).get("score") == 85
```

- [ ] **Step 3.4: 运行评分相关测试**

```bash
cd D:/CC && python -m pytest tests/test_web_v3.py -v -m "not slow"
```

Expected: all PASS (including new test_scores_synced)

- [ ] **Step 3.5: Commit**

```bash
git add src/tools/resume.py src/web/server.py tests/test_web_v3.py
git commit -m "feat: score persistence — save_score writes to CandidateStore, sync to SessionState"
```

---

### Task 4: Web 控制台更新 + server 端点适配

**Files:**
- Modify: `src/web/static/index.html` (STAGE_CN + CSS)
- Modify: `src/web/server.py` (阶段校验)

- [ ] **Step 4.1: 更新 STAGE_CN 标签**

Edit `src/web/static/index.html` — find the STAGE_CN constant and replace:

```javascript
const STAGE_CN={screen:"筛选",pre_interview:"待面试",interview:"面试",decide:"终局"};
```

- [ ] **Step 4.2: 新增 .stg-pre_interview CSS 类**

Edit `src/web/static/index.html` — add after `.stg-screen` style:

```css
.stg-pre_interview{background:#5c2d0a;color:var(--yl)}
```

- [ ] **Step 4.3: 更新 interview-complete 端点阶段校验**

Edit `src/web/server.py` — in `interview_complete` endpoint, update stage check:

```python
if state.current_stage != "interview":
    raise HTTPException(status_code=400, detail="Candidate not in interview stage")
```

(No change needed if it already checks for "interview" — verify.)

- [ ] **Step 4.4: 更新 test_web_v3.py 默认阶段断言**

Edit `tests/test_web_v3.py:60`:

```python
assert s["current_stage"] == "screen"  # was "communicate"
```

- [ ] **Step 4.5: Commit**

```bash
git add src/web/static/index.html src/web/server.py tests/test_web_v3.py
git commit -m "feat: update web console for new stage labels and CSS"
```

---

### Task 5: E2E 和集成测试更新

**Files:**
- Modify: `tests/test_e2e_v3.py`
- Modify: `tests/test_events_human_gate.py`

- [ ] **Step 5.1: 更新 test_e2e_v3.py**

Edit `tests/test_e2e_v3.py`:

```python
# Line 26: update script comments + assert
script = [
    {"type": "finish", "outcome": "pass"},                          # screen -> pre_interview
    {"type": "finish", "outcome": "advance"},                       # pre_interview -> interview
    {"type": "finish", "outcome": "pass"},                          # interview -> decide
    {"type": "finish", "outcome": "stay"},                          # decide: await human
    {"type": "tool_call", "name": "send_offer", "arguments": {}},   # hr_decision
    {"type": "finish", "outcome": "stay"},
]

# Line 52: update assert
assert stages == ["pre_interview", "interview", "decide", "decide"]

# Line 69: update comment
await sm.run("resume_02", Event("candidate_msg", {}), handler)   # screen -> pre_interview (pass), persisted

# Line 72: update assert
assert recovered.current_stage == "pre_interview"
```

- [ ] **Step 5.2: 更新 test_events_human_gate.py**

Edit `tests/test_events_human_gate.py`:

```python
# Line 39: screen(pass) → pre_interview
state = SessionState(candidate_id="c1", current_stage="screen")
# ... 
assert new_state.current_stage == "pre_interview"   # screen + pass → pre_interview

# Line 47-51: replace communicate guard test with pre_interview test
agent = _agent([Skill(name="pre_interview", description="", allowed_tools=["schedule_interview"], body="b")],
               [{"type": "finish", "outcome": "advance"}])
state = SessionState(candidate_id="c1", current_stage="pre_interview")
new_state, _ = await agent.turn(state, Event(type="candidate_msg", payload={}))
assert new_state.current_stage == "interview"   # pre_interview + advance → interview
```

- [ ] **Step 5.3: 运行 E2E + events 测试**

```bash
cd D:/CC && python -m pytest tests/test_e2e_v3.py tests/test_events_human_gate.py -v -m "not slow"
```

Expected: all PASS

- [ ] **Step 5.4: Commit**

```bash
git add tests/test_e2e_v3.py tests/test_events_human_gate.py
git commit -m "test: update e2e and events tests for new pipeline stages"
```

---

### Task 6: 清理与全量验证

- [ ] **Step 6.1: 清理 session 数据**

```bash
rm -rf D:/CC/sessions/*
```

- [ ] **Step 6.2: 运行全量快速测试**

```bash
cd D:/CC && python -m pytest -m "not slow and not requires_api_key" -v
```

Expected: all 103+ tests PASS

- [ ] **Step 6.3: 重启 Web 服务器并手动测试**

```bash
cd D:/CC/src && python -m web.server
```

1. 打开 `http://localhost:8080`
2. 选择 resume_01 → 发"你好" → Agent 应称呼姓名打招呼（screen 阶段）
3. 点"发简历" → Agent 应调用 get_candidate_resume → match_jd → send_message → pass → pre_interview
4. pre_interview 应自动发面试时间建议
5. 候选人回复"可以" → advance → interview
6. interview 应自动发起面试

- [ ] **Step 6.4: Final commit**

```bash
git add -A
git commit -m "chore: clean sessions, final verification all tests pass"
```
