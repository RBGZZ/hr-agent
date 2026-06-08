## ADDED Requirements

### Requirement: Agent 能根据对话上下文和招聘阶段识别当前场景
系统 SHALL 接收候选人招聘阶段和最近 N 条对话记录，调用 LLM 进行场景识别，返回场景类型、置信度和识别理由。

#### Scenario: 正常场景识别
- **WHEN** 给定候选人处于 `screening` 阶段，且 HR 最近一条消息为 "帮我看看他的简历跟这个岗位匹配度怎么样"
- **THEN** LLM 返回 `scene_type: "resume_screen"`, `confidence >= 0.7`, `intent: "hr_active"`

#### Scenario: 低置信度兜底
- **WHEN** 场景识别结果 `confidence < 0.7`
- **THEN** 系统标记 `needs_hr_confirm = true`，后续回复附加 "场景不确定，请确认" 提示

#### Scenario: 候选人在非支持阶段请求操作
- **WHEN** 候选人处于 `new_greeting` 阶段，但 HR 要求 "帮他约面试"
- **THEN** 系统识别为 `interview_invite` 场景，但路由矩阵返回空工具列表，标记 `unsupported_scene` 并提示 HR 当前阶段不支持该操作

### Requirement: 系统能根据路由矩阵确定需要调用的工具
系统 SHALL 维护一个外部化的"阶段 × 场景 → 工具列表"路由矩阵，在场景识别完成后自动查询并返回应调用的 MCP 工具集合。

#### Scenario: 查询路由命中
- **WHEN** `stage = "screening"`, `scene = "resume_screen"`
- **THEN** 路由矩阵返回工具列表 `["get_resume", "match_jd", "score_candidate"]`

#### Scenario: 查询路由未命中
- **WHEN** `stage = "new_greeting"`, `scene = "resume_screen"`
- **THEN** 路由矩阵返回空列表，系统标记 `unsupported_scene`

### Requirement: 路由矩阵必须外部化可配置
路由矩阵 SHALL 存储在 YAML 配置文件中，修改矩阵内容不需要更改代码。

#### Scenario: 新增场景映射
- **WHEN** 在 YAML 配置中为 `communicating` 阶段添加 `salary_talk` 场景的 `[send_message]` 映射
- **THEN** Agent 重启后，在 `communicating` 阶段识别到 `salary_talk` 场景时自动调用 `send_message` 工具

### Requirement: 低置信度场景需 HR 确认
当场景识别置信度低于阈值（默认 0.7）时，系统 SHALL 在回复中提示 HR 确认场景，不自动执行不可逆操作。

#### Scenario: 边界场景模糊
- **WHEN** 候选人消息内容既可理解为 "询问薪资" 也可理解为 "一般闲聊"，置信度 0.55
- **THEN** 系统仍按最佳猜测准备回复，但开头附加 "⚠️ 当前场景不确定（可能为 salary_talk），请确认是否正确"
