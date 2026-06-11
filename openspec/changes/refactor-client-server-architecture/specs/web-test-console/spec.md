# web-test-console Delta Specification

## Purpose
WebUI 从 Server 内嵌页面重构为候选人视角 WS 客户端，新增发送简历信号、模拟面试按钮和完整工具调用链 Trace 展示。候选人与 Agent 只能通过平台交流。

## MODIFIED Requirements

### Requirement: 事件触发面板

控制台 SHALL 能向平台触发四类候选人/测试事件：候选人消息（WebSocket `hr_input`）、发送简历（WebSocket `send_resume`）、模拟面试（WebSocket `simulate_interview`）、HR 决策（WebSocket `hr_decision`，传 `offer` 或 `reject`）。所有事件 SHALL 通过 WebSocket 连接发送到 Server，由 Server 转为平台事件推送给 Agent。面试完成事件不再通过独立 HTTP 端点触发，改为 WebUI 发送 `simulate_interview` 消息后由 Server 生成面试记录并推送。

#### Scenario: 触发发送简历
- **WHEN** 候选人点击"发送简历"按钮
- **THEN** WebUI SHALL 发送 `{"type": "send_resume", "cid": "..."}` 到 Server
- **AND** WebUI SHALL NOT 将简历内容拼成候选人文本消息
- **AND** Server SHALL 推送 resume_available 平台事件给 Agent

#### Scenario: 触发模拟面试
- **WHEN** 候选人在 pre_interview 阶段点击"模拟面试"按钮
- **THEN** WebUI SHALL 发送 `{"type": "simulate_interview", "cid": "..."}` 到 Server
- **AND** Server 生成 mock 面试记录后推送 interview_submitted 事件给 Agent

### Requirement: 会话视图

控制台 SHALL 展示当前会话状态：`current_stage`、`pending`、记忆摘要、已有评分。阶段标签 SHALL 为：screen=筛选、pre_interview=待面试、interview=面试、decide=终局。数据源 SHALL 为平台转发的 Agent `turn_done` 消息和平台保存的 Agent 快照（不再依赖 Agent 本地 session HTTP 端点）。

#### Scenario: 查看新候选人的会话
- **WHEN** 选中一个未交互过的新候选人
- **THEN** 控制台 SHALL 显示其阶段为"筛选"

### Requirement: 技能执行 Trace

控制台 Trace 面板 SHALL 以 turn card 形式展示每轮执行的：当前 stage badge、激活的技能名、完整工具调用序列（名称、参数、返回摘要、耗时）、`finish` outcome。工具调用的参数和返回摘要 SHALL 可展开查看详情。stage badge 的 CSS 类 SHALL 包含新阶段 `pre_interview` 的样式。

#### Scenario: 展示完整工具链
- **WHEN** Agent 一轮中调用了 get_candidate_resume、match_jd、send_message 三个工具
- **THEN** Trace SHALL 依次列出每个工具的名称、参数、result_summary、result_status、duration_ms

### Requirement: HR 决策门

对处于终局阶段（decide）且 `pending="hr_decision"` 的候选人，控制台 SHALL 呈现评分 + 建议，并提供由人工点击的发 offer / 发拒信按钮。该动作 SHALL 以 WebSocket `hr_decision` 消息触发（不再依赖 `POST /api/candidates/{cid}/decision` HTTP 端点）。仅在 `hr_decision` 事件那一轮系统才授予 `send_offer`/`send_rejection` 工具。

#### Scenario: 终局人工决策
- **WHEN** 选中处于 decide 阶段且 pending=hr_decision 的候选人
- **THEN** 控制台 SHALL 显示评分与建议，并仅在人工点击「发 offer」时以 `hr_decision` 事件触发发送

### Requirement: 面试控制面板

控制台 SHALL 提供面试控制面板：在 pre_interview 阶段显示"模拟面试"按钮。点击后 SHALL 发送 `simulate_interview` 消息。面试评分结果 SHALL 在 turn_done 中返回并在 Trace 面板展示。

#### Scenario: 模拟面试按钮可用性
- **WHEN** 当前阶段为 pre_interview
- **THEN** 控制台 SHALL 显示可点击的"模拟面试"按钮

## REMOVED Requirements

### Requirement: 面试控制面板（旧版）

**Reason**: 面试流程不再通过独立 HTTP 端点和多个按钮（开始面试/提前结束）操作，改为 WebUI 一键"模拟面试"后由 Server 生成完整面试记录并推送 Agent 处理。

**Migration**: 移除 `POST /api/candidates/{cid}/interview-complete` HTTP 端点；在 WebUI pre_interview 阶段显示"模拟面试"按钮。
