## ADDED Requirements

### Requirement: Agent 能安排面试
系统 SHALL 提供 `schedule_interview` 工具接口，HR 指定候选人、时间段和面试类型后，完成面试安排。

#### Scenario: 安排单人面试
- **WHEN** HR 指令 "帮张三安排下周三下午 3 点的线上面试"
- **THEN** 系统调用 `schedule_interview(candidate_id="zhangsan", time_slot="2026-06-13T15:00", type="online")`，返回 `{interview_id: "int_001", status: "scheduled"}`

#### Scenario: 面试安排成功触发阶段迁移
- **WHEN** `schedule_interview` 返回 `status: "scheduled"`
- **THEN** 候选人阶段自动从 `screening` 迁移至 `pending_interview`

### Requirement: Agent 能获取面试反馈
系统 SHALL 提供 `get_interview_feedback` 工具接口，获取指定面试的反馈内容。

#### Scenario: 获取已完成面试的反馈
- **WHEN** 系统调用 `get_interview_feedback(interview_id="int_001")`
- **THEN** 返回 `{feedback_text: "...", ratings: {communication: 4, technical: 4, overall: 4}}`

### Requirement: Agent 能取消已安排的面试
系统 SHALL 提供 `cancel_interview` 工具接口，允许 HR 取消面试并记录原因。

#### Scenario: 取消面试
- **WHEN** HR 指令 "张三的面试取消，时间冲突了"
- **THEN** 系统调用 `cancel_interview(interview_id="int_001", reason="HR时间冲突")`，返回 `{success: true}`，候选人阶段回退到 `screening`
