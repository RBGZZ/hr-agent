## Context

当前 `src/web/server.py` 是一个胖服务进程，同时承担 HTTP/WS 传输、Agent 运行时（LLM tool-use loop）、SessionManager、CandidateStore、工具执行和静态文件服务。所有组件共享一个 Python 进程空间，无法独立部署或测试。重构目标是将系统拆成“候选人-平台-Agent”三层：候选人与 Agent 不直连，所有候选人数据、消息、简历、JD、面试记录和 Agent 工作痕迹都通过平台流转。

## Goals / Non-Goals

**Goals:**
- Server 作为轻量平台模拟器，承担候选人数据事实源、消息中继、题库数据源、Agent trace 存储和静态文件托管
- Agent 作为独立客户端进程，拥有完整推理、会话运行时和持久化本地备份能力
- WebUI 作为候选人视角测试客户端，展示完整 Agent 工作细节（工具链、评分、阶段流转）
- Agent 只能通过 HTTP REST 平台 API 获取候选人资料、简历、JD、会话历史和面试记录
- 候选人与 Agent 只能通过平台交流；Agent 发消息必须调用平台 `send_message` 工具
- 平台事件（candidate_msg、resume_available、hr_decision、interview_submitted）通过 WS 推送给 Agent
- Agent 每次成功获取候选人数据后，必须持久化本地备份到 `sessions/{cid}/backup/`
- 多候选人会话隔离：单 WS 连接复用，cid 分发，per-cid session/backup 独立

**Non-Goals:**
- 不改变 SKILL.md 技能格式或 Stage Machine 逻辑
- 不改变 LLM Provider 接口或 tool_use 循环
- 不引入消息队列或持久化消息存储
- 不实现真实 BOSS API 对接（Server 仍为平台模拟器和测试题库）
- 不改变双 persona 语义

## Decisions

### D1: 三条通道，职责分离

```
通道          协议        方向              用途
────────────  ──────────  ────────────────  ──────────────────────
Webhook       WS /agent   Server → Agent     平台事件推送
Platform API  HTTP POST   Agent → Server    查资料、取简历、读历史、发消息、写 trace
Chat          WS /chat    WebUI ↔ Server    候选人消息、候选人动作、平台回显
```

- **Why**: 模拟真实招聘平台——候选人只接触平台，Agent 只接触平台 API，平台通过 WS/webhook 推事件。
- **Alternative considered**: 工具调用也走 WS。放弃原因：REST 语义更清晰（请求-响应天然配对），且与真实 BOSS API 一致。

### D2: Agent 单 WS 连接复用，cid 分发

Agent 进程只维护一条到 Server 的 WS 连接。每条消息带 `cid` 字段，Agent 内部按 cid 路由到对应 session。

- **Why**: 简单、资源高效。与当前 `SessionManager.run(cid, event, handler)` 语义一致，只是把进程内调用替换为 WS 消息。
- **Alternative considered**: 每候选人一条 WS 连接。放弃原因：16 候选人 = 16 连接，维护成本高，且当前测试题库仅 16 候选人。

### D3: Agent 内部 Session 归 Agent，平台保存对外快照

Agent 收到首条平台事件时调用 `SessionStore.load_state(cid)`：
- `sessions/{cid}/state.json` 存在 → 加载现有状态
- 不存在 → 创建 `SessionState(candidate_id=cid)` 新会话

- **Why**: 与 SessionStore 现有接口一致。Agent 内部运行时状态不依赖 Server 进程内对象；Server 保存 Agent 每轮回写的 stage/scores/pending/trace 快照，用于平台展示和审计。

### D4: 本地持久化备份自动写入，透明于 LLM

Agent 工具执行层在收到 Server 的候选人数据类 HTTP 响应后，必须自动将数据写入 `sessions/{cid}/backup/`。LLM/Skill 无需感知备份逻辑。平台仍然是权威事实源，本地备份只用于审计、恢复、调试和复盘，不能反向覆盖平台。

实现方式：Agent 的工具执行包装层在 HTTP 调用成功后，额外执行原子写文件。备份必须落盘，不允许只保存在内存中。

目录结构：
```
sessions/{cid}/
├── state.json
├── memory.jsonl
├── profile.json
└── backup/
    ├── candidate_profile.json
    ├── resume.json
    ├── conversation_history.json
    ├── jd.json
    ├── interview_records.json
    └── agent_trace.jsonl
```

- **Why**: 备份对 LLM 透明——技能代码和 prompt 无需修改，同时保留 Agent 侧完整审计副本。
- **Risk**: 本地备份与平台数据不一致。Mitigation：平台数据始终优先；再次成功拉取后覆盖快照或追加版本。

### D5: 消息协议设计

#### Server → Agent (webhook push)
```json
{
  "type": "candidate_msg",
  "cid": "resume_01",
  "payload": {"text": "你好，我是张三"}
}
```

```json
{
  "type": "resume_available",
  "cid": "resume_01",
  "payload": {"resume_id": "resume_01", "source": "platform"}
}
```

```json
{
  "type": "hr_decision",
  "cid": "resume_01",
  "payload": {"decision": "offer"}
}
```

```json
{
  "type": "interview_submitted",
  "cid": "resume_01",
  "payload": {"record": {...}}
}
```

#### Agent → Server (tool call)
```
POST /api/tools/{tool_name}
Content-Type: application/json

{"candidate_id": "resume_01", ...}
→ {"status": "ok", "data": {...}, "summary": "..."}
```

#### Server → WebUI (turn result forward)
```json
{
  "type": "turn_done",
  "cid": "resume_01",
  "reply": "张先生您好，匹配度85分...",
  "stage": "screen",
  "skill": "screen",
  "outcome": "pass",
  "prior_stage": "screen",
  "next_stage": "pre_interview",
  "pending": "",
  "tool_calls": [
    {
      "name": "get_candidate_resume",
      "arguments": {"candidate_id": "resume_01"},
      "result_summary": "获取到张XX的简历...",
      "result_status": "ok",
      "duration_ms": 45
    }
  ],
  "scores": {"screen": {"score": 85, "jd_match": 85}},
  "state_snapshot": {"candidate_name": "张XX", "has_resume": true}
}
```

### D6: 模拟面试流程

WebUI 在 stage=pre_interview 时显示"模拟面试"按钮：
1. WebUI 发送 `{"type": "simulate_interview", "cid": "resume_01"}`
2. Server 生成 mock 面试记录（复用 `interview_source.generate_mock_interview`）并推送 `interview_submitted` 事件给 Agent
3. Agent 进入 interview 技能评分流程
4. turn_done 返回评分结果给 WebUI

### D7: 发送简历流程

WebUI 的“发送简历”按钮不再生成候选人文本消息。它只向平台发送候选人动作信号：
1. WebUI 发送 `{"type": "send_resume", "cid": "resume_01"}` 到 `/ws/chat/{cid}`
2. Server 在平台侧记录候选人已提交简历，并推送 `resume_available` 事件给 Agent
3. Agent 根据事件自主判断是否调用 `get_candidate_resume`
4. Agent 通过 HTTP 工具 API 从平台获取简历
5. Agent 将简历响应持久化备份到 `sessions/{cid}/backup/resume.json`
6. Agent 通过 `send_message` 工具向平台发送回复，由平台转发给 WebUI

## Risks / Trade-offs

- **[R1] HTTP 调用增加延迟**: 工具调用从进程内函数调用变为 HTTP 往返（~1-5ms localhost）。Mitigation: localhost 延迟可忽略；未来可加缓存层避免重复调用。
- **[R2] Server 宕机 Agent 不可用**: Agent 依赖 Server 提供平台数据。Mitigation: Agent 本地备份可用于审计和恢复，但平台恢复前不作为权威数据源主动覆盖平台。
- **[R3] WS 消息乱序**: 同一 cid 的多条消息可能因 WS 异步到达乱序。Mitigation: Agent 内部用 asyncio.Lock per-cid 串行化处理，与当前 SessionManager 行为一致。
- **[R4] 前端静态文件与 Server 耦合**: 测试用 WebUI 仍由 Server 托管，未完全解耦。Mitigation: WebUI 作为独立 WS 客户端，托管的只是静态资源文件，可随时移到独立 CDN/文件服务器。

## Open Questions

- 无。
