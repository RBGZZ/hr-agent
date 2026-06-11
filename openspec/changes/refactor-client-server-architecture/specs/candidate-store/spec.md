# candidate-store Delta Specification

## Purpose
CandidateStore 从 Agent Client 侧移除，仅保留在 Server 侧作为平台模拟器的数据源。候选人资料、简历、JD、会话历史、面试记录和 Agent 对平台回写的 trace/stage 快照全部通过平台 API 读写。

## MODIFIED Requirements

### Requirement: Store 为 Server 端唯一数据源

`CandidateStore` SHALL 仅存在于 Server 进程，作为平台模拟器的候选人数据事实源。Agent Client SHALL NOT 持有 CandidateStore 实例。Agent 获取候选人资料、简历、JD、会话历史、面试记录和评分输入数据 SHALL 通过 HTTP POST /api/tools/* 端点访问 Server 的平台数据。

#### Scenario: Agent 不持有 CandidateStore
- **WHEN** Agent Client 启动
- **THEN** Agent 进程 SHALL NOT 初始化或导入 CandidateStore

#### Scenario: Agent 通过 HTTP 查询候选人数据
- **WHEN** LLM 决定调用 get_candidate_resume
- **THEN** Agent SHALL 通过 HTTP 请求 Server 端点，Server 查询 CandidateStore 后返回数据

### Requirement: 平台保存 Agent 回写数据

Server SHALL 为每个 cid 保存 Agent 回写的阶段快照、评分、pending 状态、发送消息记录和 trace。Agent 本地 SessionState 是运行时状态；平台保存的是对外展示和审计所需的 Agent 数据副本。

#### Scenario: 保存 Agent 阶段快照
- **WHEN** Agent 完成一轮并返回 stage、scores、pending
- **THEN** Server SHALL 按 cid 保存最新 Agent 阶段快照

#### Scenario: 保存 Agent 发送消息
- **WHEN** Agent 调用 send_message 工具
- **THEN** Server SHALL 将消息追加到平台会话历史
- **AND** Server SHALL 转发给对应候选人的 WebUI 连接

### Requirement: 存储接口化可替换（保留）

`CandidateStore` SHALL 定义在一个存储接口之后，使内存实现可被持久化实现替换，无需改动工具端点代码。

#### Scenario: 替换实现不动工具端点
- **WHEN** 将内存存储实现替换为持久化实现（满足同一接口）
- **THEN** API 工具端点代码 SHALL 无需修改

## REMOVED Requirements

### Requirement: Store 为候选人 stage 的唯一真相源

**Reason**: Agent 的内部运行时状态由 SessionStore 管理，但平台仍需保存 Agent 回写的阶段快照用于对外展示与审计。因此 CandidateStore 不再作为“内部运行时 stage”的唯一真相源。

**Migration**: 内部阶段由 Agent 的 SessionStore 维护并持久化到 `sessions/{cid}/state.json`。Agent 每轮通过 `turn_done` 将阶段快照回写平台，Server 保存用于 WebUI 展示。

### Requirement: 评分与报告持久化

**Reason**: 评分数据首先由 Agent 运行时生成并保存在 Agent SessionStore；平台保存 Agent 回写的评分快照用于展示和审计。

**Migration**: 评分由 Agent 的 save_score 工具通过 HTTP 调 Server 后，Agent 同步写入本地 `state.json`，Server 保存平台侧评分副本。
