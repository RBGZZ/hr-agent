## Why

`match_jd` 硬编码 `jd_01`，16 个 Mock JD 只用了 1 个。每个候选人应在简历中声明目标岗位，Agent 首次处理时加载 JD 详情并持久化到 profile.json。

## What Changes

- 16 份简历 YAML 各加 `target_jd: jd_XX` 字段（根据技能合理匹配）
- CandidateStore 新增 `get_target_jd(cid)`，返回该候选人目标 JD 的详情
- handler 首次加载 JD 到 `state.profile.jd` 并持久化
- agent.py ctx 新增 `jd_info`，screen 技能从上下文读取 jd_id 而非硬编码

## Capabilities

### New Capabilities
- `candidate-jd-mapping`: 候选人简历关联目标岗位，Agent 自动加载 JD 到记忆

### Modified Capabilities
- `skill-system`: screen 技能 match_jd 的 jd_id 从 `profile.jd` 获取

## Impact

- `tests/test_data/fixtures/resumes.yaml` — 16 行 `target_jd`
- `src/tools/datastore.py` — `get_target_jd(cid)`
- `src/web/server.py` — handler 首次加载 JD
- `src/runtime/agent.py` — ctx 新增 `jd_info`
- `src/skills/screen/SKILL.md` — jd_id 从上下文获取
