## ADDED Requirements

### Requirement: Agent 能查询候选人的当前招聘阶段
系统 SHALL 提供 `get_candidate_state` 工具接口，返回指定候选人的完整状态信息。

#### Scenario: 查询候选人状态
- **WHEN** 系统调用 `get_candidate_state(candidate_id="zhangsan")`
- **THEN** 返回 `{stage: "screening", name: "张三", tags: ["java", "高级"], stage_history: [...]}`

### Requirement: Agent 能更新候选人的招聘阶段
系统 SHALL 提供 `update_candidate_stage` 工具接口，支持手动或自动更新候选人阶段，并记录阶段变更历史。

#### Scenario: 手动推进阶段
- **WHEN** HR 指令 "把张三标记为已面试"
- **THEN** 系统调用 `update_candidate_stage(candidate_id="zhangsan", new_stage="interviewed")`，返回 `{success: true, old_stage: "pending_interview", new_stage: "interviewed"}`

#### Scenario: 自动阶段迁移
- **WHEN** 工具调用结果触发阶段迁移条件（如 `schedule_interview` 成功 → 自动变为 `pending_interview`）
- **THEN** `ToolDispatcherNode` 自动更新 `current_stage` 并追加 `stage_history`

### Requirement: Agent 能给候选人添加标签
系统 SHALL 提供 `add_candidate_tag` 工具接口，HR 可以给候选人打标签用于分类管理。

#### Scenario: 添加技能标签
- **WHEN** HR 指令 "给张三加个 'java后端' 标签"
- **THEN** 系统调用 `add_candidate_tag(candidate_id="zhangsan", tag="java后端")`，返回 `{success: true, tags: ["java", "高级", "java后端"]}`

### Requirement: Agent 能查询招聘流程统计数据
系统 SHALL 提供 `get_pipeline_stats` 工具接口，返回 HR 管辖范围内的各阶段候选人数量统计。

#### Scenario: 查看招聘漏斗
- **WHEN** HR 指令 "看看我现在整体的招聘情况"
- **THEN** 系统调用 `get_pipeline_stats(hr_id="hr_001")`，返回 `{total: 50, by_stage: {new_greeting: 15, communicating: 10, ...}}`

### Requirement: Agent 能查询候选人的阶段变更历史
系统 SHALL 提供 `get_stage_history` 工具接口，返回指定候选人完整的状态变更时间线。

#### Scenario: 查看阶段变更记录
- **WHEN** 系统调用 `get_stage_history(candidate_id="zhangsan")`
- **THEN** 返回 `[{stage: "new_greeting", entered_at: "...", exited_at: "..."}, ...]`

### Requirement: Agent 能查询即将到来的面试安排
系统 SHALL 提供 `get_upcoming_interviews` 工具接口，返回指定日期范围内的面试列表。

#### Scenario: 查看近期面试
- **WHEN** HR 指令 "这周有哪些面试"
- **THEN** 系统调用 `get_upcoming_interviews(hr_id="hr_001", date_range="this_week")`，返回 `[{interview_id, candidate_name, time}]`
