# Candidate Target JD Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 每份简历声明 target_jd，Agent 首次 turn 加载 JD 到 profile 并持久化，match_jd 从 profile 取 jd_id

**Architecture:** resumes.yaml 加 target_jd → CandidateStore.get_target_jd() → handler 首次写入 profile.jd → agent.py ctx 注入 jd_info → screen 技能读 jd_info.id

**Tech Stack:** Python 3.11+, YAML, FastAPI/WebSocket

---

## File Map

```
MODIFY  tests/test_data/fixtures/resumes.yaml  ← 16 行 target_jd
MODIFY  src/tools/datastore.py                 ← get_target_jd(cid)
MODIFY  src/web/server.py                      ← handler JD 首次加载
MODIFY  src/runtime/agent.py                   ← ctx 新增 jd_info
MODIFY  src/skills/screen/SKILL.md             ← jd_id 从上下文取
```

---

### Task 1: 数据准备 — resumes.yaml + CandidateStore

**Files:**
- Modify: `tests/test_data/fixtures/resumes.yaml`
- Modify: `src/tools/datastore.py`
- Test: `tests/test_datastore.py`

- [ ] **Step 1.1: 写失败测试 — get_target_jd 不存在**

Add to `tests/test_datastore.py`:

```python
def test_store_get_target_jd():
    store = CandidateStore()
    jd = store.get_target_jd("resume_01")
    assert jd is not None
    assert "id" in jd
    assert "title" in jd

def test_store_get_target_jd_unknown_candidate():
    store = CandidateStore()
    jd = store.get_target_jd("nonexistent")
    assert jd == {}
```

- [ ] **Step 1.2: Run test to verify it fails**

```bash
cd D:/CC && python -m pytest tests/test_datastore.py::test_store_get_target_jd tests/test_datastore.py::test_store_get_target_jd_unknown_candidate -v
```

Expected: FAIL with `AttributeError: 'CandidateStore' object has no attribute 'get_target_jd'`

- [ ] **Step 1.3: 在 resumes.yaml 添加 target_jd**

Edit `tests/test_data/fixtures/resumes.yaml` — add `target_jd: jd_XX` to each resume based on skill matching:

```yaml
# resume_01: 张三 (Java, Spring Boot, Spring Cloud)
  target_jd: jd_01    # 高级Java后端工程师
# resume_02: 李四 (Python, Django, FastAPI)
  target_jd: jd_02    # 资深Python后端开发
# resume_03: 王五 (Python, SQL, 数据分析)
  target_jd: jd_04    # 数据分析师
# resume_04: 赵六 (React, TypeScript, Node.js)
  target_jd: jd_05    # 前端React高级工程师
# resume_05: 孙七 (Python, Java, C++)
  target_jd: jd_09    # 全栈工程师
# resume_06: 周八 (Java, Go, C++)
  target_jd: jd_06    # DevOps工程师
# resume_07: 吴九 (Python, PyTorch, 机器学习)
  target_jd: jd_07    # AI算法工程师
# resume_08: 郑十 (Oracle, Java, Shell)
  target_jd: jd_13    # 数据库DBA
# resume_09: 钱十一 (Java, Spring Boot, MySQL)
  target_jd: jd_01    # 高级Java后端工程师
# resume_10: 陈十二 (C++, C, 嵌入式系统)
  target_jd: jd_16    # C++系统开发工程师
# resume_11: 刘十三 (Java, Spring Boot, MySQL)
  target_jd: jd_11    # 测试开发工程师
# resume_12: 黄十四 (Java, Spring Boot, MySQL)
  target_jd: jd_01    # 高级Java后端工程师
# resume_13: 林十五 (Java, Python, Spring Boot)
  target_jd: jd_09    # 全栈工程师
# resume_14: 何十六 (Go, Java, Kubernetes)
  target_jd: jd_06    # DevOps工程师
# resume_15: 高十七 (C#, Java, Python)
  target_jd: jd_08    # 高级产品经理
# resume_16: 罗十八 (Java, C++, Spring Boot)
  target_jd: jd_03    # 架构师
```

Each `target_jd: jd_XX` line goes inside the resume entry, same level as `basic`, `education`, `skills`, etc.

- [ ] **Step 1.4: 实现 CandidateStore.get_target_jd()**

Add method to `src/tools/datastore.py`:

```python
    def get_target_jd(self, cid: str) -> dict:
        """Return the target JD for a candidate based on their resume's target_jd field."""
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
```

- [ ] **Step 1.5: Run test to verify it passes**

```bash
cd D:/CC && python -m pytest tests/test_datastore.py -v
```

Expected: 7 PASS (5 existing + 2 new)

- [ ] **Step 1.6: Commit**

```bash
cd D:/CC && git add tests/test_data/fixtures/resumes.yaml src/tools/datastore.py tests/test_datastore.py
git commit -m "feat: add target_jd to resumes + CandidateStore.get_target_jd()"
```

---

### Task 2: JD 加载与持久化

**Files:**
- Modify: `src/web/server.py:113-116`
- Modify: `src/runtime/agent.py:47-58`

- [ ] **Step 2.1: handler 首次加载 JD 到 profile**

Edit `src/web/server.py` — in `_run_single` handler, after the profile name sync (lines 113-116), add JD loading:

```python
        # L2: Load target JD on first turn if not yet in profile
        if not new_state.profile.get("jd"):
            jd = get_store().get_target_jd(state.candidate_id)
            if jd:
                new_state.profile["jd"] = jd
```

- [ ] **Step 2.2: agent.py ctx 新增 jd_info**

Edit `src/runtime/agent.py` — add `jd_info` to ctx:

```python
        ctx = {
            "stage": state.current_stage,
            "event": {"type": event.type, "payload": event.payload or {}},
            "scores": state.scores,
            "resume_summary": state.profile.get("resume_summary", ""),
            "candidate_info": {
                "name": state.profile.get("name", ""),
                "current_stage": state.current_stage,
            },
            "jd_info": state.profile.get("jd", {}),
            "conversation": conv_text,
            "refs": self.skills.shared_references(),
        }
```

- [ ] **Step 2.3: Run web + agent tests**

```bash
cd D:/CC && python -m pytest tests/test_web_v3.py tests/test_agent_loop.py tests/test_e2e_v3.py -v -m "not slow"
```

Expected: all PASS

- [ ] **Step 2.4: Commit**

```bash
cd D:/CC && git add src/web/server.py src/runtime/agent.py
git commit -m "feat: handler loads target JD into profile, agent injects jd_info into ctx"
```

---

### Task 3: screen 技能更新

**Files:**
- Modify: `src/skills/screen/SKILL.md:21`

- [ ] **Step 3.1: 更新 match_jd 步骤**

Edit `src/skills/screen/SKILL.md` — line 21, change:

```markdown
2. **必须调用 `match_jd`** 计算与岗位（jd_id="jd_01"）的匹配度
```

to:

```markdown
2. **必须调用 `match_jd`** 计算与岗位的匹配度。jd_id 从上下文的 `jd_info.id` 获取
```

- [ ] **Step 3.2: Run full test suite**

```bash
cd D:/CC && python -m pytest -m "not slow and not requires_api_key" -q
```

Expected: all PASS

- [ ] **Step 3.3: Commit and push**

```bash
cd D:/CC && git add src/skills/screen/SKILL.md && git commit -m "feat: screen skill reads jd_id from context jd_info instead of hardcoded jd_01" && git push origin feat/web-v3-cutover
```
