# interview-scoring-agent Specification

## Purpose
TBD - created by archiving change split-conversation-and-scoring-agents. Update Purpose after archive.
## Requirements
### Requirement: InterviewRecord 输入契约

面试评分图 SHALL 接受一份 `InterviewRecord`，字段包括 `candidate_id`、`interview_id`、`type`（tech | hr）、可选的 `transcript`（面试过程转写）、`feedback`（面试官/系统反馈）、`ratings`（维度评分）。`transcript` 与 `feedback` 中 SHALL 至少存在其一。评分图 SHALL 同时接受上下文（候选人简历、目标 JD）。评分图 SHALL NOT 关心记录来自真人面试还是模拟面试。

#### Scenario: 记录缺少过程与结果
- **WHEN** 提交的 InterviewRecord 既无 transcript 也无 feedback
- **THEN** 评分图 SHALL 拒绝该记录并返回错误，不产出评分

#### Scenario: 真人与模拟记录同等处理
- **WHEN** 提交一份来自真人面试官反馈的记录，或一份来自 sim 转写的记录
- **THEN** 评分图 SHALL 以相同流程处理，产出同种结构的评分

### Requirement: 多维评分产出

面试评分图 SHALL 产出结构化评分：`score`（0-100 整数，必填）、`verdict`（pass | fail，必填）、`report`（文字报告，必填）、`highlights`、`concerns`；`dimensions`（各维度分）尽力而为、可空。MVP 复用现有 `provider.score_candidate`。`verdict` SHALL 在 `score` 达到阈值时为 pass、否则 fail。

#### Scenario: 高分通过
- **WHEN** 评分图对一份记录计算出 score ≥ 通过阈值
- **THEN** 产出的 verdict SHALL 为 pass
- **AND** 产出 SHALL 含 report

#### Scenario: 低分不通过
- **WHEN** 计算出 score 低于通过阈值
- **THEN** verdict SHALL 为 fail

### Requirement: 由记录提交触发、拉模式写回

面试评分图 SHALL 在一份 InterviewRecord 被提交时运行（不轮询）。运行结束 SHALL 将 `score` / `dimensions` / `verdict` / `report` 写回 store（按 candidate_id + interview_id/轮次）。评分图 SHALL NOT 向候选人发送任何消息，也 SHALL NOT 直接触发对话图（拉模式）。

#### Scenario: 评分写回 store
- **WHEN** 评分图对候选人某轮面试完成评分
- **THEN** store 中该候选人该轮 SHALL 可读到 score / verdict / report
- **AND** 全程 SHALL NOT 有任何候选人可见消息被发送

### Requirement: 独立可触发入口

面试评分 Agent SHALL 可独立于对话流程被触发，拥有自己的入口（REST 端点；开发期附带"生成模拟面试记录"的入口），无需先驱动对话图。

#### Scenario: 独立评分调用
- **WHEN** 通过评分入口提交某 interview_id 的记录
- **THEN** 评分图 SHALL 独立运行并完成写回，无需对话图参与

