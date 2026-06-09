# scene-workflows Specification

## Purpose
TBD - created by archiving change split-conversation-and-scoring-agents. Update Purpose after archive.
## Requirements
### Requirement: 对话图独立编译且不含面试节点

系统 SHALL 将招聘对话流程编译为一张独立的图 `conversation_graph`，其节点集合仅包含 `entry`、`scene_router`、`message_workflow`、`resume_screen_workflow`、`resume_score`、`interview_invite_workflow`、`response`、`end`。该图 SHALL NOT 包含 `interview_sim_workflow`、`interview_feedback_workflow`、`interview_score` 节点——面试的主持与评分由独立的面试评分图负责。

#### Scenario: 对话图节点集合
- **WHEN** 编译 `conversation_graph`
- **THEN** 其节点集合 SHALL 包含 entry / scene_router / message_workflow / resume_screen_workflow / resume_score / interview_invite_workflow / response
- **AND** SHALL NOT 包含任何 interview_sim / interview_feedback / interview_score 节点

#### Scenario: 对话图可独立运行
- **WHEN** 以候选人消息触发 `conversation_graph`
- **THEN** 图 SHALL 完整跑通至 response 并产出 `pending_response`，全程不依赖面试评分图

### Requirement: SceneRouter 不再强制面试路由

SceneRouter SHALL NOT 在 `stage ∈ {tech_interview, hr_interview}` 时强制路由到面试模拟节点。处于面试阶段的候选人消息 SHALL 按正常场景识别路由（如消息/邀约工作流），因为真正的面试进行与评分发生在对话图之外。

#### Scenario: 面试阶段的普通消息
- **WHEN** stage=tech_interview 且候选人发来一条普通消息（如确认面试时间）
- **THEN** SceneRouter SHALL 按场景识别正常路由（不强制跳 interview_sim）
- **AND** workflow_target SHALL NOT 为 interview_sim_workflow

### Requirement: 终局阶段产出面向 HR 的建议

当 entry 从 store 读到候选人处于终局阶段（hr 面通过待发 offer=offer_pending、或面试失败=eliminated）时，对话 Agent SHALL 产出**面向 HR** 的复核内容（评分、报告、建议），SHALL NOT 自动向候选人发送 offer 或拒信。

#### Scenario: 待发 offer 不自动发送
- **WHEN** entry 从 store 读到 stage=offer_pending
- **THEN** 对话 Agent SHALL 产出面向 HR 的 offer 建议（含评分/报告摘要）
- **AND** SHALL NOT 自动向候选人发送 offer 消息

#### Scenario: 面试失败不自动发拒信
- **WHEN** entry 从 store 读到候选人 stage=eliminated（面试失败）
- **THEN** 对话 Agent SHALL 向 HR 呈现淘汰建议
- **AND** SHALL NOT 自动向候选人发送拒信

### Requirement: 中间推进保持自动

非终局的阶段推进（如 tech 面通过 → 进入 hr 面）SHALL 允许对话 Agent 自动进行（如自动发起下一轮面试邀约），无需人工闸门。

#### Scenario: tech 通过自动约 HR 轮
- **WHEN** entry 从 store 读到 stage=hr_interview（由 tech 面通过推进而来）
- **THEN** 对话 Agent MAY 自动发起 HR 轮面试邀约，无需人工确认

