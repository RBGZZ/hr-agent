## 1. 基础设施搭建

- [ ] 1.1 创建 `tests/test_data/` 目录及子目录结构（fixtures/, snapshots/ 分方法子目录）
- [ ] 1.2 创建 `tests/judge/` 包（__init__.py, base.py, verdict.py, rubric.py, deepseek_judge.py）
- [ ] 1.3 在 `pyproject.toml` 中注册 pytest markers: `slow`, `requires_api_key`
- [ ] 1.4 扩展 `tests/conftest.py`：添加 `deepseek_provider` fixture、`judge_provider` fixture、`--save-snapshots` / `--update-snapshots` CLI 标志

## 2. 测试数据：候选人画像（16 份）

- [ ] 2.1 创建 `tests/test_data/fixtures/resumes.yaml`，定义 8 大类字段 schema
- [ ] 2.2 编写 profile 01-04：张三(资深Java)、李四(初级Python)、王五(金融转行)、赵六(全栈JS)
- [ ] 2.3 编写 profile 05-08：孙七(清华应届)、周八(资深架构师)、吴九(AI博士)、郑十(国企IT)
- [ ] 2.4 编写 profile 09-12：冯十一(频繁跳槽)、陈十二(45岁C++)、褚十三(Gap2年)、卫十四(外包出身)
- [ ] 2.5 编写 profile 13-16：蒋十五(创业CTO)、沈十六(只要远程)、韩十七(海归英语强)、杨十八(薪资倒挂)

## 3. 测试数据：JD 岗位描述（16 份）

- [ ] 3.1 创建 `tests/test_data/fixtures/jds.yaml`，定义 JD schema
- [ ] 3.2 编写 jd_01-04：高级Java、初级Python、技术架构师、数据分析师
- [ ] 3.3 编写 jd_05-08：前端React、DevOps、AI算法、技术产品经理
- [ ] 3.4 编写 jd_09-12：全栈工程师、移动端开发、测试开发、安全工程师
- [ ] 3.5 编写 jd_13-16：数据库DBA、运维工程师、技术总监、C++系统开发

## 4. 测试数据：交叉评分矩阵（30 对）

- [ ] 4.1 创建 `tests/test_data/score_candidate_cases.yaml`
- [ ] 4.2 定义 8 对高匹配组合（match_score ≥ 80 期望）
- [ ] 4.3 定义 8 对中匹配组合（60-79 期望）
- [ ] 4.4 定义 8 对低匹配组合（40-59 期望）
- [ ] 4.5 定义 6 对不匹配组合（< 40 期望）

## 5. 场景路由测试题（14 题）

- [ ] 5.1 创建 `tests/test_data/route_scene_cases.yaml`
- [ ] 5.2 覆盖全部 10 个 SceneType（每类型至少 1 题）
- [ ] 5.3 添加 2 个歧义/边界场景（含期望低置信度验证）
- [ ] 5.4 添加 2 个不同 stage 的同场景验证

## 6. JD 匹配测试题（12 题）

- [ ] 6.1 创建 `tests/test_data/match_jd_cases.yaml`
- [ ] 6.2 编写 4 题高匹配、4 题中匹配、2 题低匹配、2 题极低/不匹配

## 7. 回复生成测试题（12 题）

- [ ] 7.1 创建 `tests/test_data/generate_response_cases.yaml`
- [ ] 7.2 每道题附带 rubric（must_include, tone, forbidden）
- [ ] 7.3 覆盖全部 10 个 SceneType + 2 个 need_confirm 场景

## 8. 对话摘要及其他测试题（3 题）

- [ ] 8.1 创建 `tests/test_data/summarize_cases.yaml`
- [ ] 8.2 覆盖正常多轮对话、空对话、单轮对话

## 9. LLM Judge 引擎

- [ ] 9.1 实现 `tests/judge/base.py`（IJudge 抽象类，JudgeVerdict 数据类）
- [ ] 9.2 实现 `tests/judge/verdict.py`（JudgeVerdict 结构：verdict, score, dimensions, issues, suggestions）
- [ ] 9.3 实现 `tests/judge/rubric.py`（各方法评判标准：evaluate_response/route_scene/score）
- [ ] 9.4 实现 `tests/judge/deepseek_judge.py`（DeepSeekJudge，继承 IJudge）
- [ ] 9.5 创建 `tests/test_data/judge_config.yaml`（provider, model, threshold）

## 10. 快照系统

- [ ] 10.1 实现快照保存逻辑：`--save-snapshots` 标志触发，按 method/test_id 写入 JSON
- [ ] 10.2 实现快照加载与对比：结构 diff，标记 snapshot_changed
- [ ] 10.3 实现快照更新：`--update-snapshots` 标志触发全量覆盖
- [ ] 10.4 集成 Judge：快照变化时自动触发重新评估

## 11. 真机测试主文件

- [ ] 11.1 创建 `tests/test_deepseek_live.py`，5 个 TestClass
- [ ] 11.2 实现 TestSceneRoutingLive（pytest.mark.parametrize 从 YAML 加载）
- [ ] 11.3 实现 TestScoringLive
- [ ] 11.4 实现 TestMatchJDLive
- [ ] 11.5 实现 TestResponseLive（含 Judge 评估）
- [ ] 11.6 实现 TestSummaryLive
- [ ] 11.7 添加全局 skipif（DEEPSEEK_API_KEY 未设置时自动跳过）

## 12. 验证与文档

- [ ] 12.1 本地运行全套 71 道测试题，确认通过
- [ ] 12.2 验证 `--save-snapshots` 生成快照文件
- [ ] 12.3 验证 `--update-snapshots` 更新快照
- [ ] 12.4 验证 `pytest -m "not slow"` 跳过真机测试不影响现有 73 题
- [ ] 12.5 更新 `docs/agent-workflow.html` 补充测试题库信息
