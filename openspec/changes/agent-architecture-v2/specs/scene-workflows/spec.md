# Scene Workflows

## ADDED Requirements

### Requirement: 场景到工作流路由

SceneRouterNode SHALL 输出 `(scene_type, workflow_target)` 而非仅 `scene_type` 字符串。系统 SHALL 根据 scene_type 路由到对应的场景专属工作流节点。

#### Scenario: 简历筛选场景路由
- **WHEN** stage=screening 且 HR 输入 "帮我分析张三简历匹配度"
- **THEN** SceneRouter SHALL 输出 workflow="resume_screen_workflow"
- **AND** Graph SHALL 路由到 ResumeScreenWorkflow 节点

#### Scenario: 消息类场景路由
- **WHEN** scene_type ∈ {greeting, salary_talk, ask_resume, follow_up, objection_handle, info_query, general_chat}
- **THEN** Graph SHALL 路由到 MessageWorkflow 节点

### Requirement: 消息工作流

MessageWorkflow SHALL 处理 19 个纯消息场景。内部调用 `send_message` 工具将 HR 输入发送给候选人。SHALL 不触发阶段迁移或评分。

#### Scenario: 发送消息
- **WHEN** scene=greeting 且 last_hr_input="你好，方便聊聊吗？"
- **THEN** MessageWorkflow SHALL 调用 send_message(cid, content="你好，方便聊聊吗？")

### Requirement: 简历筛选工作流

ResumeScreenWorkflow SHALL 调用 `get_candidate_resume` 和 `match_jd` 两个工具，参数从 AgentState 动态获取（jd_id 从 state["active_jd_id"] 读取，不再硬编码）。完成后 SHALL 路由到 ResumeScoreNode。

#### Scenario: 动态参数注入
- **WHEN** state["active_jd_id"] = "jd_01"
- **THEN** match_jd SHALL 以 jd_id="jd_01" 调用

#### Scenario: 触发评分
- **WHEN** ResumeScreenWorkflow 完成工具调用
- **THEN** Graph SHALL 路由到 ResumeScoreNode

### Requirement: 面试邀约工作流

InterviewInviteWorkflow SHALL 调用 `schedule_interview` 工具，参数从 state["interview_time_slot"] 和 state["interview_type"] 读取。成功后 SHALL 触发阶段迁移到下一面试阶段。

#### Scenario: 面试安排成功
- **WHEN** schedule_interview 返回 {status: "scheduled", interview_id: "int_001"}
- **THEN** current_stage SHALL 迁移到下一面试阶段

### Requirement: 面试反馈工作流

InterviewFeedbackWorkflow SHALL 调用 `get_interview_feedback` 工具获取面试反馈。完成后 SHALL 路由到对应评分节点。

### Requirement: EntryNode 会话感知

EntryNode SHALL 在每次调用时自动执行：获取候选人状态 (get_candidate_state)、检查简历是否存在、无简历时主动发送邀请消息。

#### Scenario: 无简历候选人自动邀请
- **WHEN** candidate_id="c002" 且 has_resume=False 且 intent="candidate_msg"
- **THEN** EntryNode SHALL 自动调用 send_message 发送简历邀请
