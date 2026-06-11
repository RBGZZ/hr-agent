# session-runtime Delta Specification

## Purpose
Session 运行时状态从 Server 迁移到 Agent Client 本地管理。Server 作为平台保存候选人数据和 Agent 回写快照；Agent 通过 WebSocket 接收平台事件，内部按 cid 串行化处理。

## MODIFIED Requirements

### Requirement: 事件驱动统一入口

系统 SHALL 提供 `run(candidate_id, event)` 作为 Agent Client 内部的唯一入口，`event.type ∈ {candidate_msg, resume_available, interview_submitted, hr_decision}`。事件 SHALL 通过 Server 的 WebSocket `/ws/agent` 推送到达。系统 SHALL 按 `session.current_stage` 加载技能，并把该 event 喂入技能上下文。

#### Scenario: 通过 WS 接收候选人消息事件
- **WHEN** 候选人在 WebUI 发送消息，Server 通过 WS 推送给 Agent
- **THEN** Agent SHALL 解析 WS 消息中的 event，调用 run(cid, event)

#### Scenario: 通过 WS 接收简历可用事件
- **WHEN** 候选人在 WebUI 点击发送简历，Server 通过 WS 推送 resume_available 给 Agent
- **THEN** Agent SHALL 解析该事件，调用 run(cid, event)
- **AND** Agent SHALL 根据技能判断是否调用平台 API 获取简历

### Requirement: 会话隔离（保留）

不同候选人的会话状态与记忆 SHALL 互不可见、互不影响。Agent Client 单 WS 连接复用，内部按 cid 分发到独立 session。

#### Scenario: 单连接多候选人隔离
- **WHEN** Agent 单 WS 连接先后收到 resume_01 和 resume_02 的 candidate_msg
- **THEN** 两者 SHALL 加载各自独立的 SessionState，记忆不串

### Requirement: 并发按会话串行（保留）

Agent SHALL 对同一 cid 的事件串行处理（asyncio.Lock per-cid），允许不同 cid 并发处理。

#### Scenario: 同 cid 不乱序
- **WHEN** 同一候选人的两条 candidate_msg 通过 WS 快速到达
- **THEN** 二者 SHALL 串行处理，不发生状态竞态

### Requirement: SessionStore 懒加载

Agent SHALL 在收到首条平台事件时调用 SessionStore.load_state(cid) 加载会话。若 sessions/{cid}/state.json 不存在，SHALL 创建新 SessionState(candidate_id=cid)。Server SHALL NOT 预创建或持有 Agent 内部运行时 session。

#### Scenario: 首条消息触发懒加载
- **WHEN** Agent 收到 resume_01 的首条 candidate_msg 或 resume_available
- **THEN** SHALL 加载或创建 sessions/resume_01/ 的会话状态

#### Scenario: 后续消息复用已加载 session
- **WHEN** Agent 收到 resume_01 的第二条 candidate_msg
- **THEN** SHALL 复用已加载的 SessionState，不重新创建

### Requirement: Agent 不直接读取候选人事实数据

Agent SessionState SHALL NOT be pre-populated from local CandidateStore or WebUI payloads for candidate facts. Candidate profile, resume, JD, conversation history and interview records SHALL be obtained through platform tool APIs when needed.

#### Scenario: 简历事件只带引用
- **WHEN** Agent 收到 resume_available 事件
- **THEN** event payload SHALL contain only platform reference data such as resume_id
- **AND** Agent SHALL call get_candidate_resume to obtain the resume content

### Requirement: 并发实现接口预留（保留）

`SessionManager` 与会话存储 SHALL 定义在接口之后，使文件存储实现可被替换，而不改动技能与 agent 循环代码。

#### Scenario: 实现可换
- **WHEN** 将文件存储替换为 DB 实现（满足同一接口）
- **THEN** 技能与 agent 循环代码 SHALL 无需修改
