# DeepSeek Live Tests

## ADDED Requirements

### Requirement: 场景路由真机测试

系统 SHALL 提供至少 14 道 route_scene 真机测试题，覆盖全部 10 个 SceneType 及 2 个歧义场景。

#### Scenario: 明确简历筛选场景
- **WHEN** stage=screening 且 hr_input 包含 "帮我分析简历匹配度"
- **THEN** route_scene 返回 scene_type="resume_screen" 且 confidence ≥ 0.7

#### Scenario: 薪资谈判场景
- **WHEN** stage=communicating 且对话包含 "你们薪资能给多少"
- **THEN** route_scene 返回 scene_type="salary_talk"

#### Scenario: 模糊输入低置信度
- **WHEN** stage=communicating 且 hr_input 为 "嗯好的"
- **THEN** route_scene 返回 confidence < 0.7

#### Scenario: 输出结构完整
- **WHEN** 任意有效输入调用 route_scene
- **THEN** result SHALL 包含 scene_type, confidence, intent, reason 四个字段，scene_type ∈ SceneType 枚举，intent ∈ IntentType 枚举，0 ≤ confidence ≤ 1

### Requirement: 候选人评分真机测试

系统 SHALL 提供至少 30 道 score_candidate 真机测试题，覆盖高/中/低/不匹配四个匹配区间、空简历、面试反馈评分、应届生等边界场景。

#### Scenario: 高匹配候选人评分
- **WHEN** resume 与 JD 高度匹配（技能/经验/学历均符合）
- **THEN** score ≥ 70, highlights.length ≥ 2, reasons 包含 "匹配"或"符合"

#### Scenario: 低匹配候选人评分
- **WHEN** resume 与 JD 不匹配（技能完全不同）
- **THEN** score ≤ 60, concerns.length ≥ 2

#### Scenario: 面试阶段评分
- **WHEN** stage="interviewed" 且提供 interview_feedback
- **THEN** score 基于反馈内容而非简历内容

#### Scenario: 输出结构完整
- **WHEN** 任意有效输入调用 score_candidate
- **THEN** result SHALL 包含 score, reasons, highlights, concerns 四个字段，0 ≤ score ≤ 100，reasons/highlights/concerns 为非空 list

### Requirement: JD 匹配真机测试

系统 SHALL 提供至少 12 道 match_jd 真机测试题，覆盖完全匹配、部分匹配、不匹配、空简历四种场景。

#### Scenario: 完全匹配
- **WHEN** resume 技能树与 JD must_have_skills 完全重叠
- **THEN** match_score ≥ 80, dimension_scores.skill ≥ 80

#### Scenario: 技术栈不匹配
- **WHEN** resume 技能与 JD 要求无交集
- **THEN** match_score ≤ 40, dimension_scores.skill ≤ 40

### Requirement: 回复生成真机测试

系统 SHALL 提供至少 12 道 generate_response 真机测试题，覆盖全部 10 个 SceneType，每道题附带评判标准（must_include, tone, forbidden）。

#### Scenario: 简历筛选回复包含必要要素
- **WHEN** scene=resume_screen 生成回复
- **THEN** 回复 SHALL 包含匹配度评分、候选人亮点、风险提示、建议操作

#### Scenario: 薪资谈判回复不承诺薪资
- **WHEN** scene=salary_talk 生成回复
- **THEN** 回复 SHALL 包含薪资范围和福利亮点，不 SHALL 包含确切承诺数字（除非 template 明确要求）

### Requirement: 对话摘要真机测试

系统 SHALL 提供至少 3 道 summarize_conversation 真机测试题，覆盖正常对话和空对话。

#### Scenario: 正常对话摘要
- **WHEN** 输入 3 轮以上对话
- **THEN** summary 非空，key_points 覆盖对话主要话题

### Requirement: 测试标记和条件跳过

所有真机测试 SHALL 标记为 `pytest.mark.slow` 和 `pytest.mark.requires_api_key`。当环境变量 `DEEPSEEK_API_KEY` 未设置时，测试自动 skip。

#### Scenario: 无 API Key 时跳过
- **WHEN** DEEPSEEK_API_KEY 环境变量未设置
- **THEN** 所有真机测试 SHALL 被 skip，不报 FAIL
