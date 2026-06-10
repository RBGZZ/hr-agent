# score-persistence Specification

## Purpose
`save_score` 工具写入 CandidateStore 后，评分数据同步到 SessionState.scores 并随 session 文件持久化，供后续阶段读取。

## ADDED Requirements

### Requirement: save_score 写入 CandidateStore

`save_score` 工具 SHALL 将评分数据写入 `CandidateStore._scores[cid]`，以阶段名称为 key（如 `"interview"`）。

#### Scenario: 保存面试评分
- **WHEN** Agent 调用 `save_score(candidate_id="resume_01", stage="interview", score_data={...})`
- **THEN** CandidateStore 中 `resume_01` 的 scores SHALL 包含 `"interview"` 键及其数据

### Requirement: 评分同步到 SessionState

每次 Agent turn 完成后，系统 SHALL 从 `CandidateStore.get_scores(cid)` 拉取评分数据，并 SHALL 同步写入 `SessionState.scores`。

#### Scenario: 同步评分到 session
- **WHEN** turn 处理完成且 CandidateStore 中有新评分
- **THEN** SessionState.scores SHALL 更新为 CandidateStore 中的最新数据

### Requirement: 评分随 session 持久化

SessionState 写入 `state.json` 时，scores 字段 SHALL 被包含并持久化到磁盘。

#### Scenario: 评分持久化
- **WHEN** turn 完成后 SessionStore.save_state 被调用
- **THEN** state.json 中 SHALL 包含 `scores` 字段及所有评分数据
- **AND** 重启后 SHALL 能从 state.json 恢复评分
