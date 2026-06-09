# candidate-store Specification

## Purpose
TBD - created by archiving change split-conversation-and-scoring-agents. Update Purpose after archive.
## Requirements
### Requirement: Store 为候选人 stage 的唯一真相源

`CandidateStore` SHALL 是候选人 stage 的唯一真相源。`entry` SHALL 始终以 store 中的 stage 为准读取（不再优先使用 checkpointer 中残留的 stage）。所有阶段迁移（简历评分推进、面试评分推进、面试邀约推进）SHALL 持久化写回 store，而不仅写入 `AgentState`。

#### Scenario: 阶段迁移持久化到 store
- **WHEN** 简历评分通过、流程推进到 tech_interview
- **THEN** `store` 中该候选人的 stage SHALL 变为 tech_interview（不只存在于 checkpointer）

#### Scenario: entry 以 store 为准
- **WHEN** entry 运行且 store 中该候选人 stage 与传入 state 不一致
- **THEN** entry SHALL 采用 store 中的 stage 作为当前阶段

### Requirement: InterviewRecord 持久化

`CandidateStore` SHALL 按 `(candidate_id, interview_id)` 持久化 `InterviewRecord`，并提供读写接口供"面试来源"写入、面试评分图读取。

#### Scenario: 写入并读回面试记录
- **WHEN** 一份 InterviewRecord 被写入 store
- **THEN** 评分图 SHALL 能按 candidate_id + interview_id 读回同一记录

### Requirement: 评分与报告持久化

`CandidateStore` SHALL 按候选人与面试轮次持久化评分结果（score / verdict / dimensions）与报告（report），供对话 Agent 的终局复核读取。

#### Scenario: 评分结果可被对话 Agent 读取
- **WHEN** 评分图写回某候选人某轮的 score 与 report
- **THEN** 对话 Agent 在终局阶段 SHALL 能从 store 读到该评分与报告用于呈现给 HR

### Requirement: 存储接口化可替换

`CandidateStore` SHALL 定义在一个存储接口之后，使内存实现可被持久化实现（如 SQLite/DB）替换，而无需改动任一图（对话图 / 评分图）的节点代码。

#### Scenario: 替换实现不动图
- **WHEN** 将内存存储实现替换为持久化实现（满足同一接口）
- **THEN** 对话图与评分图的节点代码 SHALL 无需修改即可工作

