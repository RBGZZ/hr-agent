# web-test-console Specification

## Purpose
Single-agent v3 web console with a 3-panel layout (Chat | Trace | Test Bank), event-driven turn execution, skill trace cards, session view, interview control panel, and a human-gated offer/rejection panel.

## Requirements
### Requirement: 事件触发面板

控制台 SHALL 能向单 Agent 触发三类事件：候选人消息（WebSocket `hr_input`）、面试完成（`POST /api/candidates/{cid}/interview-complete`）、HR 决策（`POST /api/candidates/{cid}/decision`，传 `offer` 或 `reject`）。

#### Scenario: 触发面试完成
- **WHEN** 在控制台对某候选人提交一份面试记录
- **THEN** SHALL 以 `event.type=interview_completed` 调用该会话的 run

### Requirement: 会话视图

控制台 SHALL 展示当前会话状态：`current_stage`、`pending`、记忆摘要、已有评分。阶段标签 SHALL 为：screen=筛选、pre_interview=待面试、interview=面试、decide=终局。数据源为 `GET /api/candidates/{cid}/session`。默认阶段 SHALL 为 screen。

#### Scenario: 查看新候选人的会话
- **WHEN** 选中一个未交互过的新候选人
- **THEN** 控制台 SHALL 显示其阶段为"筛选"

### Requirement: 技能执行 Trace

控制台 Trace 面板 SHALL 以 turn card 形式展示每轮执行的：当前 stage badge、激活的技能名、工具调用序列与 `finish` outcome。stage badge 的 CSS 类 SHALL 包含新阶段 `pre_interview` 的样式。

#### Scenario: pre_interview 轮 Trace
- **WHEN** 处理 `pre_interview` 阶段的一轮
- **THEN** Trace SHALL 显示 `stage=pre_interview`、`skill=pre_interview`、工具序列与 outcome

### Requirement: HR 决策门

对处于终局阶段（decide）且 `pending="hr_decision"` 的候选人，控制台 SHALL 呈现评分 + 建议，并提供由人工点击的 🟢发offer / 🔴发拒信 按钮。该动作 SHALL 以 `POST /api/candidates/{cid}/decision` 触发，SHALL NOT 自动发送。仅在 `hr_decision` 事件那一轮系统才授予 `send_offer`/`send_rejection` 工具。

#### Scenario: 终局人工决策
- **WHEN** 选中处于 decide 阶段且 pending=hr_decision 的候选人
- **THEN** 控制台 SHALL 显示评分与建议，并仅在人工点击「发 offer」时以 `hr_decision` 事件触发发送

### Requirement: 面试控制面板

控制台 SHALL 提供面试控制面板：仅在 interview 阶段显示状态（等待开始/进行中/已完成）、对话轮数、评分，并提供"开始面试"和"提前结束"按钮。

#### Scenario: 显示面试状态
- **WHEN** 当前阶段为 interview
- **THEN** 控制台 SHALL 显示面试状态、send_message 调用次数、评分（如有）

### Requirement: Test Bank 显示阶段与评分

候选人列表 SHALL 按更新后的阶段标签（筛选/待面试/面试/终局）显示每位候选人的当前 stage 与评分徽章。

#### Scenario: 候选人列表带新阶段徽章
- **WHEN** 加载候选人列表
- **THEN** 每行 SHALL 显示更新后的阶段标签及已有评分
