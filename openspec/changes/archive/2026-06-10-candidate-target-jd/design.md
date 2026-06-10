## Context

`match_jd(resume_id, jd_id="jd_01")` 硬编码了 JD。16 个候选人有不同技能背景，应与 16 个 JD 中的合理目标匹配。

## Decisions

### 1. 简历 YAML 加 `target_jd`

每个简历加一行 `target_jd: jd_XX`，基于技能列表人工分配：
- Java → jd_01 (高级Java后端)
- Python → jd_02 (Python后端) 或 jd_07 (AI算法)
- 数据分析 → jd_04 (数据分析师)
- 前端 → jd_05 (前端React)
- 等等

### 2. 首次 turn 加载 JD

handler 在 `state.profile.jd` 为空时，调用 `CandidateStore.get_target_jd(cid)` 获取 JD，写入 `new_state.profile["jd"]`。后续 turn 直接从 profile 读取，不重复加载。

### 3. JD 信息传入 LLM 上下文

agent.py 的 ctx 新增 `jd_info`，包含 title、department、salary_range、requirements。screen 技能的 match_jd 调用从此字段取 jd_id。

### 4. profile.json 结构

```json
{
  "name": "李四",
  "resume_summary": "...",
  "jd": {
    "id": "jd_07",
    "title": "AI算法工程师",
    "department": "AI研究院",
    "salary_range": "35K-60K"
  }
}
```
