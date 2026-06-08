## ADDED Requirements

### Requirement: Agent 能解析候选人简历
系统 SHALL 提供 `parse_resume` 工具接口，接收简历文本或 URL，返回结构化的简历数据。

#### Scenario: 解析文本简历
- **WHEN** 系统调用 `parse_resume(resume_text="张三，5年Java开发经验...")`
- **THEN** 返回结构化数据 `{education: [...], experience: [...], skills: [...]}`

### Requirement: Agent 能计算简历与 JD 的匹配度
系统 SHALL 提供 `match_jd` 工具接口，对候选人的结构化简历和岗位 JD 进行匹配分析，返回总体匹配分和各维度分数。

#### Scenario: JD 匹配计算
- **WHEN** 系统调用 `match_jd(resume_id="zhangsan", jd_id="jd_001")`
- **THEN** 返回 `{overall_score: 78, dimensions: {skill: 85, experience: 72, education: 80}}`

### Requirement: Agent 能获取候选人简历
系统 SHALL 提供 `get_candidate_resume` 工具接口，根据候选人 ID 获取其简历内容。

#### Scenario: 获取已投递简历
- **WHEN** 系统调用 `get_candidate_resume(candidate_id="zhangsan")`
- **THEN** 返回 `{resume_text: "...", parsed: {edu: [...], exp: [...], skills: [...]}}`

### Requirement: 简历评分结果可持久化保存
系统 SHALL 提供 `save_score` 工具接口，将评分结果与候选人关联存储。

#### Scenario: 保存筛选评分
- **WHEN** 系统调用 `save_score(candidate_id="zhangsan", stage="screening", score_data={...})`
- **THEN** 返回 `{score_id: "sc_001", saved_at: "2026-06-08T..."}`，评分记录与候选人关联
