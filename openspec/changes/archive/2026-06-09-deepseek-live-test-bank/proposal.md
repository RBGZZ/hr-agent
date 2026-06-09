## Why

当前 Agent 系统的 73 个测试全部使用 Mock LLM Provider，无法验证 DeepSeek 真机的场景路由精度、评分合理性和回复质量。系统需要一套真机验证题库，确保 LLM 行为符合预期，并在模型升级时能检测到回归变化。

## What Changes

- 新增 **71 道真机测试题**，覆盖 DeepSeekProvider 全部 6 个方法
- 新增 **16 份结构化候选人画像**（含 8 大类 30+ 字段：基础信息、教育、工作经历、技能、资格证书、语言、项目、薪资）
- 新增 **16 份 JD 岗位描述**，覆盖常见技术岗位
- 新增 **LLM Judge 引擎**：用另一个 LLM 做裁判，对回复质量做多维度严格评估
- 新增 **快照测试机制**：保存首次输出，后续对比检测行为变化
- 测试标记为 `slow` + `requires_api_key`，默认不在 CI 中运行

## Capabilities

### New Capabilities
- `test-data-fixtures`: 16 份候选人画像 + 16 份 JD 的结构化 YAML 数据集，包含教育、技能、资格证书、工作经历等完整字段
- `deepseek-live-tests`: 真机 API 测试套件，参数化驱动全部 6 个 LLM 方法（route_scene, score_candidate, match_jd, generate_response, summarize_conversation, chat）
- `llm-judge-engine`: 基于 LLM 的回复质量评估引擎，支持多维度评判（结构正确性、语义合理性、模板符合度、专业度），Judge Provider 可替换
- `snapshot-testing`: 输出快照采集与对比机制，首次运行 `--save-snapshots`，后续运行自动对比并标记变化

### Modified Capabilities
<!-- 不修改现有 spec -->

## Impact

- 新增文件：`tests/test_deepseek_live.py`, `tests/test_data/` (10+ YAML 文件), `tests/judge/` (4 个 Python 文件), `tests/test_data/snapshots/` (快照目录)
- 新增依赖：无需新 pip 包（使用现有 openai SDK + PyYAML）
- 新增 pytest marker：`slow`, `requires_api_key`
- 配置文件：`tests/test_data/judge_config.yaml`（Judge Provider 可配置）
- 不影响现有代码路径，仅新增测试层
