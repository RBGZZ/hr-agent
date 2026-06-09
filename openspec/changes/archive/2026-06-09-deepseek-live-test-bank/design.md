## Context

当前 test suite 全部使用 MockLLMProvider，无法验证 DeepSeek 真机行为。需要一套独立于日常 CI 的真机测试体系，覆盖全部 LLM 方法、使用真实感数据、具备输出质量评估和回归检测能力。

约束：
- 使用现有 openai SDK + PyYAML，不引入新 pip 依赖
- 测试标记为 `slow`，默认跳过
- 不与现有 73 个单元测试耦合

## Goals / Non-Goals

**Goals:**
- 建立 71 道参数化真机测试题，覆盖 DeepSeekProvider 全部 6 个 LLM 方法
- 16 份结构化候选人画像 + 16 份 JD，含完整字段（教育/技能/证书/语言/项目等）
- LLM Judge 引擎：用另一 LLM 对回复质量做多维度严格评估
- 快照机制：首次 `--save-snapshots` 保存输出，后续运行自动对比

**Non-Goals:**
- 不在 CI 中默认运行（需要 API Key）
- 不修改任何 src/ 下的生产代码
- 不覆盖 WebSocket/CLI 入口层（只测 LLM Provider 层）
- 不做性能/延迟测试

## Decisions

### D1: 测试数据格式 — YAML

选择 YAML 而非 JSON/Python dict：
- **理由**: 简历和 JD 包含大量中文文本，YAML 可读性最好，支持多行字符串和注释
- **替代方案**: JSON — 不支持注释和模板字符串，维护困难；Python dict — 无法被非 Python 工具读取

### D2: 测试组织 — 按 LLM 方法分组

```
test_deepseek_live.py
├── TestSceneRoutingLive     ← route_scene (14题)
├── TestScoringLive          ← score_candidate (30题)
├── TestMatchJDLive          ← match_jd (12题)
├── TestResponseLive         ← generate_response (12题)
└── TestSummaryLive          ← summarize_conversation (3题)
```

- **理由**: 每个方法有不同的输入/输出 schema 和验证逻辑，分组清晰
- **替代方案**: 单一 test class 统一 parametrize — 不同方法的 fixture 和 assertion 差异太大

### D3: Judge 引擎 — 可替换 Provider 抽象

```
tests/judge/
├── base.py          ← IJudge 抽象接口
├── deepseek_judge.py ← DeepSeek 作为 Judge（当前实现）
├── rubric.py        ← 每种方法的评判标准
└── verdict.py       ← JudgeVerdict 数据结构
```

- **理由**: 后续可切换到 Claude/GPT 做 Judge，只需实现新 Provider
- Judge 配置外部化到 `judge_config.yaml`，类似 src/ 中的 LLM Provider 工厂模式
- Judge 评判维度：结构正确性、语义合理性、模板符合度、专业度
- 通过阈值：总分 ≥ 60 且维度通过率 ≥ 75%

### D4: 快照目录 — 按方法分目录

```
snapshots/
├── route_scene/     ← sc_greeting_01.json, ...
├── score_candidate/ ← score_high_match_01.json, ...
├── match_jd/        ← match_perfect_01.json, ...
├── response/        ← gr_greeting_01.json, ...
└── summarize/       ← sm_normal_01.json, ...
```

- 快照内容：输出 + 输入哈希 + 模型名 + 时间戳 + Judge 裁决
- CLI 标志：`--save-snapshots`(首次) / `--update-snapshots`(模型升级后)
- 快照文件 git tracked，变更在 PR 中可见

### D5: 候选人画像字段 — 8 大类 30+ 字段

```
basic          name, age, gender, location, current_status
education[]    school, degree, major, start_year, end_year, gpa
experience[]   company, title, start_date, end_date, description,
               achievements[], team_size, tech_stack[]
skills[]       name, level(精通/熟练/了解), years
certifications[] name, issuing_org, year, expiry
languages[]    language, proficiency(母语/流利/读写/基础)
projects[]     name, role, duration, description, tech_stack[], highlights[]
salary         current_monthly, expected_monthly_min, expected_monthly_max,
               current_annual_package
other          work_preference, availability, github_url, notes
```

### D6: pytest marker 体系

```ini
# pyproject.toml
[tool.pytest.ini_options]
markers = ["slow: Tests that call real APIs (requires API key)",
           "requires_api_key: Tests that need LLM API credentials"]
```

默认运行 `pytest -m "not slow"` 跳过真机测试。

## Risks / Trade-offs

- **[Risk] LLM 输出非确定性** → 不对比精确值，用 Judge 做语义评估 + 结构验证。快照对比仅作为辅助检测，不自动 fail
- **[Risk] DeepSeek API 不稳定** → 每个 test class 使用 `pytest.mark.flaky` 可选重试；超时设置 60s/题
- **[Risk] Judge 本身也可能误判** → Judge 裁决结果记录在快照中可人工复核；`borderline` 状态不自动 fail
- **[Trade-off] 快照文件体积** — 71 个 JSON 文件共约 1-2 MB，git 管理合理
- **[Trade-off] 16份简历维护成本** — 每个画像约 80 行 YAML，总量可控；结构统一便于批量更新
