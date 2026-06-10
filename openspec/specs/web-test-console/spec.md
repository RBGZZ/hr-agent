# web-test-console Specification

## Purpose
Single-agent v3 web console with a 3-panel layout (Chat | Trace | Test Bank), event-driven turn execution, skill trace cards, session view, mock interview simulation, and a human-gated offer/rejection panel.

## Requirements
### Requirement: 事件触发面板

控制台 SHALL 能向单 Agent 触发三类事件：候选人消息（WebSocket `hr_input`）、面试完成（`POST /api/candidates/{cid}/interview-complete`）、HR 决策（`POST /api/candidates/{cid}/decision`，传 `offer` 或 `reject`）。

#### Scenario: 触发面试完成
- **WHEN** 在控制台对某候选人提交一份面试记录
- **THEN** SHALL 以 `event.type=interview_completed` 调用该会话的 run

### Requirement: 会话视图

控制台 SHALL 展示当前会话状态：`current_stage`、`pending`、记忆摘要 / 最近轮、已有评分。数据源为 `GET /api/candidates/{cid}/session`。

#### Scenario: 查看会话
- **WHEN** 选中一个候选人
- **THEN** 控制台 SHALL 显示其会话的阶段、pending 标志与评分

### Requirement: 技能执行 Trace

控制台 Trace 面板 SHALL 以 turn card 形式展示每轮执行的：当前 stage badge、激活的技能名、工具调用序列（`tool_calls`）与 `finish` outcome（stay/advance/pass/fail）。WebSocket 事件流为 `turn_start` → `turn_done`。

#### Scenario: 一轮 Trace
- **WHEN** 处理 `screen` 阶段的一轮
- **THEN** Trace SHALL 显示 `stage=screen`、`skill=screen`、工具序列（如 get_candidate_resume、match_jd）与 outcome

### Requirement: HR 决策门

对处于终局阶段（decide）且 `pending="hr_decision"` 的候选人，控制台 SHALL 呈现评分 + 建议，并提供由人工点击的 🟢发offer / 🔴发拒信 按钮。该动作 SHALL 以 `POST /api/candidates/{cid}/decision` 触发，SHALL NOT 自动发送。仅在 `hr_decision` 事件那一轮系统才授予 `send_offer`/`send_rejection` 工具。

#### Scenario: 终局人工决策
- **WHEN** 选中处于 decide 阶段且 pending=hr_decision 的候选人
- **THEN** 控制台 SHALL 显示评分与建议，并仅在人工点击「发 offer」时以 `hr_decision` 事件触发发送

### Requirement: 面试操作区

控制台 SHALL 提供面试模拟区：可对候选人"生成模拟面试记录"（调用 `POST /api/candidates/{cid}/mock-interview`），查看生成的 `InterviewRecord` transcript，并通过"提交评分"触发 `POST /api/candidates/{cid}/interview-complete` 来运行 interview 技能的评分分支。

#### Scenario: 生成并提交模拟面试
- **WHEN** 在面试操作区对某候选人点击"生成记录"再点击"提交评分"
- **THEN** 控制台 SHALL 先展示生成的 InterviewRecord，再提交 interview-complete 事件并在 Trace 中显示评分结果

### Requirement: 评分卡与报告渲染

控制台 SHALL 渲染面试评分产出：当前 stage、skill、outcome、tool_calls 与 reply。

#### Scenario: 展示评分结果
- **WHEN** interview-complete 返回
- **THEN** 控制台 SHALL 展示该候选人的 skill/outcome/tool_calls/reply

### Requirement: Test Bank 显示阶段与评分

候选人列表（Test Bank）SHALL 显示每位候选人来自 SessionStore 的当前 stage 与评分徽章。数据源为 `GET /api/candidates/{cid}/session`。

#### Scenario: 候选人列表带阶段徽章
- **WHEN** 加载候选人列表
- **THEN** 每行 SHALL 显示该候选人的当前 stage 及已有评分
