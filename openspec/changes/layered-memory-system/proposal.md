## Why

当前对话记忆存储在 `CandidateStore._conversations`（纯内存），服务器重启后全部丢失。`SessionStore.memory.jsonl` 已设计但从未写入。`memory.py` 的 token 预算压缩逻辑已实现但从未接入。需要激活现有基础设施，实现三层持久化记忆。

## What Changes

- **BREAKING** 新增 `L2 profile.json`：持久化候选人档案（name, skills, resume_summary），首次获取简历后 LLM 生成摘要存入
- 激活 `L3 memory.jsonl`：handler 每轮追加对话记录（含 role, content, stage, ts），启动时一次性加载到 `SessionState.conversation`
- SessionState 新增 `conversation: list[dict]` 和 `profile: dict` 字段
- 移除 `CandidateStore._conversations` 的对话存储职责（send_message 工具不再直接写 CandidateStore）
- agent.py ctx 改为从 `state.conversation`（内存）读取对话上下文，不再调 CandidateStore API
- `GET /api/candidates/{cid}/conversation` API 改为从 SessionStore 读取

## Capabilities

### New Capabilities
- `layered-memory`: L1 会话状态 + L2 候选人档案 + L3 对话流水，三层独立文件持久化
- `resume-summarization`: 首次 `get_candidate_resume` 后 LLM 自动生成简历摘要存入 profile.json

### Modified Capabilities
- `session-runtime`: SessionState 新增 conversation 和 profile 字段；会话启动时加载全部记忆文件
- `candidate-store`: 移除对话存储职责，专注简历/JD/评分的 Mock 数据源

## Impact

- `src/runtime/session_store.py` — SessionState 新增字段 + 新增 profile 读写方法
- `src/runtime/agent.py` — ctx 从 state.conversation + state.profile 读取
- `src/web/server.py` — handler 写入 memory.jsonl + profile.json；conversation API 改为读 SessionStore
- `src/tools/communication.py` — send_message 不再写 CandidateStore
- `src/tools/datastore.py` — 移除 _conversations 相关逻辑
