## ADDED Requirements

### Requirement: 系统能在简历筛选阶段对候选人进行 LLM 语义评分
系统 SHALL 在 `screening` 阶段调用 LLM 对候选人进行综合评分，评分维度包括 JD 匹配度、技能评估、经验评估、教育背景等。

#### Scenario: 筛选阶段评分
- **WHEN** 系统处于 `screening` 阶段，传入候选人简历和 JD
- **THEN** LLM 返回 `{score: 82, reasons: ["技能匹配度高", "有相关行业经验"], highlights: ["曾在头部公司任职", "项目经验契合"], concerns: ["跳槽频率略高"]}`

### Requirement: 系统能在面试后对候选人进行 LLM 语义评分
系统 SHALL 在 `interviewed` 阶段调用 LLM 对候选人面试表现进行评分，评分维度包括沟通能力、技术能力、文化匹配等。

#### Scenario: 面试反馈评分
- **WHEN** 系统处于 `interviewed` 阶段，传入面试反馈内容和候选人简历
- **THEN** LLM 返回 `{score: 75, reasons: ["技术基础扎实", "沟通表达略有不足"], highlights: ["问题解决思路清晰"], concerns: ["团队协作经验较少"]}`

### Requirement: 评分结果以结构化格式存储
评分结果 SHALL 包含 `score`（0-100整数）、`reasons`（评分理由列表）、`highlights`（亮点列表）、`concerns`（风险点列表）四个标准字段。

#### Scenario: 评分数据结构验证
- **WHEN** LLM 评分完成
- **THEN** 返回数据结构包含 `score: int`, `reasons: list[str]`, `highlights: list[str]`, `concerns: list[str]` 四个字段

### Requirement: LLM Provider 接口支持多模型切换
系统 SHALL 定义 `ILLMProvider` 抽象接口，包含 `chat()`, `score_candidate()`, `match_jd()`, `summarize_conversation()` 四个方法。通过工厂模式按配置选择具体实现。

#### Scenario: 切换 LLM Provider
- **WHEN** 修改配置文件中的 `llm_provider` 从 `deepseek` 改为 `openai`
- **THEN** 系统使用 OpenAI 的 SDK 和 API 进行所有 LLM 调用，Agent 其他层无任何代码变更

#### Scenario: 不支持的 Provider
- **WHEN** 配置文件中指定了一个未注册的 Provider 名称
- **THEN** 系统在启动时抛出 `ValueError("Unknown provider: xxx")` 并给出支持列表

### Requirement: DeepSeek 为首个 LLM Provider 实现
系统 SHALL 实现 `DeepSeekProvider` 类，基于 DeepSeek API（openai-compatible 接口）完成所有 LLM 调用。

#### Scenario: DeepSeek 评分调用
- **WHEN** `LLMProviderFactory.create("deepseek", config={"api_key": "...", "model": "deepseek-chat"})`
- **THEN** 返回一个可用的 `DeepSeekProvider` 实例，后续 `score_candidate()` 调用使用 DeepSeek API 完成
