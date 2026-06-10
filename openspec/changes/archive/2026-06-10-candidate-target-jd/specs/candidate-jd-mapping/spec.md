# candidate-jd-mapping Specification

## Purpose
候选人简历关联目标岗位，Agent 首次处理时自动加载 JD 并持久化到 profile.json。

## ADDED Requirements

### Requirement: 候选人目标岗位声明

每份简历 SHALL 声明 `target_jd` 字段，指向 `jds.yaml` 中的岗位 ID。CandidateStore SHALL 提供 `get_target_jd(cid)` 返回该候选人目标 JD 的完整信息。

#### Scenario: 获取候选人目标 JD
- **WHEN** 调用 `get_target_jd("resume_01")`
- **THEN** SHALL 返回 jd_01 的 title、department、salary_range 等字段

### Requirement: JD 首次加载持久化

Agent 首次处理候选人时，若 `state.profile.jd` 为空，SHALL 从 CandidateStore 加载目标 JD 并写入 profile.json。

#### Scenario: 首次加载 JD
- **WHEN** 候选人首次发送消息且 profile.jd 为空
- **THEN** handler SHALL 从 CandidateStore 获取目标 JD
- **AND** SHALL 写入 new_state.profile["jd"]
- **AND** 后续 turn SHALL 直接从 profile 读取，不重复加载
