## Why

当前 4 阶段流水线（communicate → screen → interview → decide）存在两个结构性问题：communicate 和 screen 本质上是"获取简历→评分"的连续动作，分开导致用户需要手动触发第二次；screen(pass) 之后直接进入 interview 缺少面试协调缓冲期。同时 interview 阶段依赖外部提交面试记录进行评分，不支持 Agent 自主面试。

## What Changes

- **BREAKING** 合并 `communicate` 和 `screen` 为单一 `screen` 阶段，覆盖打招呼/FAQ/索要简历/JD匹配/通知候选人全流程
- **BREAKING** 新增 `pre_interview` 阶段，位于 screen 和 interview 之间，负责面试时间协调与确认
- **BREAKING** 移除阶段迁移的 guard 函数（原 communicate→screen 简历检查由 screen 技能内部处理）
- **BREAKING** 移除 `get_interview_feedback` 工具在 interview 技能中的使用，改为 Agent 自主面试
- interview 阶段改为 Agent 主动面试：回顾简历→出题→多轮问答→评分→通知候选人→状态存档
- `save_score` 工具的评分结果同步到 SessionState.scores 并持久化
- 会话默认阶段从 `communicate` 改为 `screen`

## Capabilities

### New Capabilities
- `pre-interview-stage`: 面试前协调阶段——Agent 主动通知候选人通过筛选，建议默认面试时间，调用 schedule_interview 预占时段，根据候选人反馈调整时间，确认后推进到 interview
- `agent-led-interview`: Agent 自主面试——进入 interview 后 Agent 主动发起，回顾简历生成个性化问题，进行 3-5 轮问答，LLM 自行判断面试结束条件，调用 save_score 保存评分并通知候选人结果
- `score-persistence`: 评分持久化——save_score 工具写入 CandidateStore 后同步到 SessionState.scores，随 state.json 持久化，供 decide 阶段读取

### Modified Capabilities
- `stage-machine`: 阶段集合从 `["communicate", "screen", "interview", "decide"]` 变为 `["screen", "pre_interview", "interview", "decide"]`；移除 guard 函数；默认阶段改为 screen
- `skill-system`: STAGE_SKILL_MAP 更新——移除 communicate 映射，新增 pre_interview；screen 技能 allowed-tools 新增 send_message；interview 技能 allowed-tools 改为 [send_message, get_candidate_resume, save_score]
- `web-test-console`: STAGE_CN 标签更新——移除"沟通"，新增"待面试"；新增 .stg-pre_interview CSS 类；候选人默认阶段显示为"筛选"

## Impact

- `src/pipeline/stage_machine.py` — STAGES, _ADVANCE, guard 移除
- `src/skills/loader.py` — STAGE_SKILL_MAP
- `src/skills/communicate/` — 删除整个目录
- `src/skills/screen/SKILL.md` — 合并 communicate 职责
- `src/skills/pre_interview/SKILL.md` — 新建
- `src/skills/interview/SKILL.md` — 改为 Agent 自主面试
- `src/tools/schemas.py` — save_score 描述更新
- `src/web/server.py` — handler 同步 scores 到 state；默认阶段；interview-complete 端点阶段校验
- `src/web/static/index.html` — STAGE_CN, CSS
- `src/runtime/session_store.py` — DEFAULT_STAGE
- 测试文件多处理更新（stage_machine, skill_loader, web, e2e, events, session_store）
