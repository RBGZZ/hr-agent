# Implementation Tasks

## 1. 会话与记忆层（先行，可独立测）

- [ ] 1.1 定义 `SessionState` + `Store`/`Session` 接口（`src/runtime/session_store.py`）；`state.json` 读写用临时文件 + `os.replace` 原子写
- [ ] 1.2 `memory.jsonl` 追加写 + tail 读 + offset 标记；加载时容错跳过崩溃损坏的尾行
- [ ] 1.3 简历：源文件索引 + 首读摘要缓存进 `state.json`（复用 `provider.summarize_conversation`）
- [ ] 1.4 工作上下文 assembler：结构化事实 + `resume.summary` + 摘要前缀 + 最近后缀；token 估算 + **可配阈值（settings.yaml，数字待填）**
- [ ] 1.5 增量选择性压缩（oldest-first、已完成阶段优先，复用 `summarize_conversation`）；磁盘 `memory.jsonl` 不改写
- [ ] 1.6 热/冷缓存：活跃会话内存缓存（state + 摘要 + 最近窗口）+ 懒加载 + 不活跃淘汰
- [ ] 1.7 `SessionManager`（`src/runtime/session_manager.py`）：per-candidate `asyncio.Lock`（整轮 load→run→save 持锁）、`get_or_create`、跨会话并行；接口预留文件锁/DB
- [ ] 1.8 单测：跨重启恢复 / append-only / 原子写 / 阈值压缩（喂视图变、磁盘全量不变）/ 同会话串行 + 跨会话并行 + 隔离

## 2. Agent loop + 技能装载

- [ ] 2.1 SKILL.md 解析（frontmatter `name`/`description`/`allowed-tools` + 正文；`name` 必须等于目录名，否则报错）
- [ ] 2.2 `SkillRegistry` + `STAGE_SKILL_MAP`（配置）+ 按 `session.current_stage` 确定性加载
- [ ] 2.3 loader：按当前技能 `allowed-tools` 暴露工具子集 + 注入 `src/skills/_shared/references/`
- [ ] 2.4 mock 工具调用 provider（可脚本化、确定性）+ 真实 DeepSeek function-calling 适配
- [ ] 2.5 `agent_loop`（`src/runtime/agent_loop.py`）：以 SKILL.md 正文为系统提示，LLM 自主调白名单工具，直至 `finish(outcome)`
- [ ] 2.6 单测：白名单生效（越权调用被拒）/ 确定性加载 / `finish` 解析 / mock 循环跑通

## 3. 阶段状态机 + 4 个技能

- [ ] 3.1 `Stage` 改为 4 宏阶段（communicate/screen/interview/decide）；`eliminated` 作 decide 产出；interview 用 `round` 字段
- [ ] 3.2 `pipeline.next_stage` 适配 4 阶段 + `outcome ∈ {stay,advance,pass,fail}` + 护栏校验（对照 store）
- [ ] 3.3 `src/skills/communicate/SKILL.md`（用 writing-skills 方法论；跨阶段答疑引用共享 FAQ）
- [ ] 3.4 `src/skills/screen/SKILL.md`（get_candidate_resume + match_jd → pass/fail）
- [ ] 3.5 `src/skills/interview/SKILL.md`（candidate_msg→约面/logistics(stay)；interview_completed→评分(pass/fail)）
- [ ] 3.6 `src/skills/decide/SKILL.md`（产出 HR 建议；`allowed-tools` 不含 send_*）
- [ ] 3.7 `src/skills/_shared/references/faq.md`（薪资/福利/工时/公司/常见异议）
- [ ] 3.8 单测：迁移全分支 + 护栏（无简历不进 screen）

## 4. 事件入口 + 人工闸 + 收编面试评分

- [ ] 4.1 事件类型（candidate_msg/interview_completed/hr_decision）+ `run(candidate_id, event)` 经 SessionManager
- [ ] 4.2 人工闸：仅 `hr_decision` 事件那一轮由 loader 临时授予 `send_offer`/`send_rejection`
- [ ] 4.3 收编 v2 面试评分逻辑为 interview 技能的评分分支（复用 `InterviewRecord` + `provider.score_candidate`）
- [ ] 4.4 单测：interview_completed→评分→pass/fail→迁移；decide 平时无 send 工具、hr_decision 才有

## 5. 退役 scene + 折回双图 + 控制台

- [ ] 5.1 删除 `scene_router.py` / `route_matrix.yaml` / `response_templates.yaml` / `SceneType`；`interview_graph` 评分折回 skill；清理 v2 双图节点
- [ ] 5.2 `web/server.py`：事件 doors（消息 WS / `POST /api/interviews/{id}/complete` / `POST /api/candidates/{cid}/decision`）+ 会话视图 API（stage/pending/记忆摘要/评分）
- [ ] 5.3 `web/static/index.html`：单 Agent 控制台——事件触发面板 + 会话视图 + 技能执行 Trace（skill 名/工具序列/outcome）+ HR 决策门
- [ ] 5.4 更新 `CLAUDE.md` 架构为 v3

## 6. 集成与并发验证

- [ ] 6.1 e2e 全流程（communicate→screen→interview 技术+HR→decide），mock provider
- [ ] 6.2 并发隔离 e2e：多候选人并行 / 同候选人串行 / 跨重启恢复
- [ ] 6.3 全量快测通过；手测控制台单 Agent 全流程，确认无自动 offer/拒信
