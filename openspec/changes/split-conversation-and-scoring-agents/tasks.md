# Implementation Tasks

## 1. 存储层：Store 真相源（先行，修隐患）

- [x] 1.1 在 `src/tools/datastore.py` 抽出 `Store` 接口（stage / scores / report / InterviewRecord 的读写），保留内存实现，预留持久化实现位
- [x] 1.2 定义 `InterviewRecord` 结构（candidate_id, interview_id, type[tech|hr], transcript?, feedback?, ratings?）及 store 的 record 读写
- [x] 1.3 store 增加权威 `get_stage` / `set_stage`；将 `resume_score`、`interview_score`、`interview_invite_workflow` 的阶段迁移改为写回 store（不止写 AgentState）
- [x] 1.4 `entry` 改为始终以 store 的 stage 为准（移除"仅当 current_stage 不在 state 时才用 store"的逻辑）
- [x] 1.5 store 增加按候选人 + 面试轮次的 scores / report 读写
- [x] 1.6 单测：阶段迁移后 `store.get_stage` 反映新值；entry 以 store 为准（验证修复"stage 仅存 checkpointer"隐患）

## 2. 拆分对话图 (scene-workflows)

- [x] 2.1 从 `src/graph/graph.py` 移除 `interview_sim` / `interview_feedback` / `interview_score` 节点及相关边，得到 `conversation_graph`（保留 `stream_graph`）
- [x] 2.2 `scene_router` 移除 `tech/hr` 阶段强制 `interview_sim` 路由，改为正常场景识别
- [x] 2.3 `interview_sim_workflow` 迁出为开发期"面试来源"模块（生成 `InterviewRecord` 写入 store），不再属于任一主流程图
- [x] 2.4 终局阶段：entry 读到 `offer_pending` / `eliminated` 时，对话图产出**面向 HR** 的建议输出（不向候选人发消息）
- [x] 2.5 回归测试：对话图节点集合不含面试节点；tech/hr 阶段普通消息不跳 sim；既有对话/简历/邀约 e2e 仍通过

## 3. Pipeline 迁移规则 (pipeline-rules)

- [x] 3.1 新增 `src/pipeline/rules.py`：`next_stage(stage, verdict)` 纯函数（tech+pass→hr_interview；hr+pass→offer_pending；fail→eliminated）
- [x] 3.2 终局态复用现有 `eliminated`（pass→offer_pending、fail→eliminated），不新增 stage；人工闸由行为保证（Agent 不自动发 offer/拒信）
- [x] 3.3 单测：`next_stage` 覆盖全部分支映射

## 4. 面试评分图 (interview-scoring-agent)

- [x] 4.1 新增 `src/graph/nodes/interview/ingest_record.py`：校验 transcript / feedback 至少其一，否则报错
- [x] 4.2 将 `interview_score` 迁入评分图：MVP 复用 `provider.score_candidate` 产出 score + 阈值 verdict + report（dimensions 尽力而为、可空）；多维 rubric 升级留后续
- [x] 4.3 新增 report 节点：组织面向 HR 的报告，经 `next_stage` 写回 store（score / verdict / report / 新 stage）
- [x] 4.4 新增 `src/graph/interview_graph.py`：编译评分图（独立 MemorySaver）+ stream 支持（发出本图的 `run_start.nodes`）
- [x] 4.5 单测：喂 record → 断言多维评分与 verdict；缺 transcript&feedback → 报错；写回后可从 store 读到；全程无候选人消息、不触发对话图（拉模式）

## 5. 入口与 REST 门

- [x] 5.1 `src/web/server.py` 新增 `POST /api/interviews/{interview_id}/score`：拉起评分图并返回结果（进程内，结构预留队列）
- [x] 5.2 新增 `POST /api/candidates/{cid}/mock-interview`：dev 面试来源——生成 `InterviewRecord` 写入 store
- [x] 5.3 新增 store 读取 API：候选人 stage / scores / report / InterviewRecord（供前端徽章与终局复核）
- [x] 5.4 确认 CLI（hr_active）与 web（candidate_msg）的 persona intent 每轮显式传递不受拆分影响

## 6. Web 控制台升级 (web-test-console)

- [x] 6.1 前端动态 Trace：改用 `run_start.nodes` 动态建节点条，移除 hardcode 的 `NODES` 常量
- [x] 6.2 面试操作区：对 tech/hr 阶段候选人「生成模拟面试 → 展示 InterviewRecord → 评分」（调 5.1 / 5.2）
- [x] 6.3 评分卡 + 报告渲染（多维分 / verdict / report），评分图运行时在中间 Trace 显示
- [x] 6.4 Test Bank 候选人行展示来自 store 的 stage + 评分徽章（调 5.3）
- [x] 6.5 HR 终局复核面板：`offer_pending` / `eliminated` 候选人展示评分+报告+建议，offer / 拒信为人工动作（不自动发送）

## 7. 集成验证

- [x] 7.1 e2e 回环测试：约面试 → 生成 record → 评分 → stage 经 store 推进 → 对话 Agent 终局复核呈现
- [x] 7.2 全量快测通过：`pytest -m "not slow and not requires_api_key"`
- [x] 7.3 手测：web 控制台跑通两个 Agent 的动态 Trace 与面试评分卡；确认无 offer/拒信被自动发送
