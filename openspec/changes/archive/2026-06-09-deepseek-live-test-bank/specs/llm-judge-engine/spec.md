# LLM Judge Engine

## ADDED Requirements

### Requirement: Judge 抽象接口

系统 SHALL 提供 IJudge 抽象基类，定义 evaluate_response、evaluate_scene_route、evaluate_score 三个方法。Judge Provider 可通过工厂模式创建和切换。

#### Scenario: DeepSeek Judge 可实例化
- **WHEN** judge_config.yaml 中 provider="deepseek"
- **THEN** JudgeFactory.create() SHALL 返回 DeepSeekJudge 实例

#### Scenario: 未实现 Provider 抛错
- **WHEN** 创建不存在的 Judge Provider
- **THEN** SHALL raise ValueError

### Requirement: 回复质量多维度评估

系统 SHALL 对 generate_response 输出做 4 个维度评估：结构正确性（must_include 检查）、语义合理性（内容是否合理）、模板符合度（tone 是否符合场景）、专业度（语言是否得体）。

#### Scenario: 合格回复通过评估
- **WHEN** 回复包含所有 must_include 要素、tone 符合场景、无禁止内容
- **THEN** verdict SHALL 为 "pass"，dimensions 各维度 pass=true，score ≥ 60

#### Scenario: 缺失要素回复未通过
- **WHEN** 回复缺失 must_include 中的关键要素（如 resume_screen 缺失评分）
- **THEN** verdict SHALL 为 "fail" 或 "borderline"，dimensions.结构正确性.pass=false

### Requirement: 场景路由结果评估

系统 SHALL 对 route_scene 输出评估：scene_type 是否合理、confidence 与歧义程度是否匹配。

#### Scenario: 明确场景路由通过
- **WHEN** 有明显意图的输入路由到正确场景
- **THEN** verdict="pass"

#### Scenario: 明显错误路由未通过
- **WHEN** "帮我约面试" 被路由到 salary_talk
- **THEN** verdict="fail"

### Requirement: 评分结果评估

系统 SHALL 对 score_candidate 输出评估：score 值是否在合理范围、reasons/highlights/concerns 是否与简历和 JD 内容相关。

#### Scenario: 评分合理
- **WHEN** 高匹配简历得分 85 且 reasons 提到相关经验
- **THEN** verdict="pass"

#### Scenario: 评分明显偏差
- **WHEN** 完全不匹配简历得分 > 70
- **THEN** verdict="fail"

### Requirement: Judge 配置外部化

Judge Provider 和评判阈值 SHALL 通过 `tests/test_data/judge_config.yaml` 配置，支持 `${ENV_VAR}` 环境变量替换。

#### Scenario: 配置加载
- **WHEN** judge_config.yaml 中 threshold.score_min=60, dimensions_pass_rate=0.75
- **THEN** 总分 < 60 的评估 SHALL 返回 verdict="fail"，维度通过率 < 75% SHALL 返回 verdict="fail"
