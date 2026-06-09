# web-test-console Specification

## Purpose
TBD - created by archiving change split-conversation-and-scoring-agents. Update Purpose after archive.
## Requirements
### Requirement: 动态 Trace 支持两个 Agent

Web 控制台的 Trace 面板 SHALL 依据每次运行的 `run_start.nodes` 事件动态渲染节点条，而非使用前端 hardcode 的固定节点列表。如此对话图与面试评分图各自运行时，Trace SHALL 都能正确显示当前 Agent 的节点流。

#### Scenario: 评分图的 Trace
- **WHEN** 面试评分图运行并发出 run_start（携带评分图的节点列表）
- **THEN** Trace 面板 SHALL 显示评分图的节点（ingest / score / report），而非对话图节点

#### Scenario: 对话图的 Trace
- **WHEN** 对话图运行并发出 run_start
- **THEN** Trace 面板 SHALL 显示对话图节点

### Requirement: 面试操作区

控制台 SHALL 提供面试操作区：可对处于 tech/hr 阶段的候选人"生成一场模拟面试"（开发期面试来源），查看生成的 `InterviewRecord`，并触发评分。

#### Scenario: 生成并评分模拟面试
- **WHEN** 在面试操作区对某候选人点击"生成模拟面试"再点击"评分"
- **THEN** 控制台 SHALL 先展示生成的 InterviewRecord，再触发面试评分图并在 Trace 中显示其运行

### Requirement: 评分卡与报告渲染

控制台 SHALL 渲染面试评分图的产出：多维评分、verdict、文字报告。

#### Scenario: 展示评分结果
- **WHEN** 面试评分完成
- **THEN** 控制台 SHALL 展示该候选人该轮的多维评分、verdict 与报告

### Requirement: Test Bank 显示阶段与评分

候选人列表（Test Bank）SHALL 显示每位候选人来自 store 的当前 stage 与评分（简历分 / 面试分）徽章。

#### Scenario: 候选人列表带阶段徽章
- **WHEN** 加载候选人列表
- **THEN** 每行 SHALL 显示该候选人的当前 stage 及已有评分

### Requirement: HR 终局复核面板

对于处于终局阶段（offer_pending / eliminated）的候选人，控制台 SHALL 呈现评分+报告+建议，并提供由人工操作的 offer / 拒信动作（不自动发送）。

#### Scenario: 终局复核呈现建议
- **WHEN** 选中一个处于 offer_pending 的候选人
- **THEN** 控制台 SHALL 展示评分、报告与 offer 建议
- **AND** offer / 拒信 SHALL 仅在人工点击对应动作时才发送

