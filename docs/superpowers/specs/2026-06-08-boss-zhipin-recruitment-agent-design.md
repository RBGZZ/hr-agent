# BOSS 直聘招聘人事 Agent — 设计方案

> 日期: 2026-06-08
> 状态: 设计中

---

## 1. 概述

### 1.1 项目目标

开发一个面向 BOSS 直聘的招聘人事 Agent，能够根据**招聘阶段 + 对话上下文**自动识别场景，精准调用工具并生成智能化回复。

### 1.2 核心需求

| 需求 | 说明 |
|------|------|
| 场景感知 | 根据招聘阶段 × 对话意图，自动识别当前场景 |
| 精准工具调用 | 不同场景自动选择合适的工具（Mock 实现，接口预留） |
| 智能回复生成 | 综合工具返回 + 评分结果 + 对话上下文，生成回复 |
| 多环节评分 | LLM 语义评分（简历筛选、面试反馈等） |
| DeepSeek 为主 LLM | 当前使用 DeepSeek API，通过 Provider 接口支持未来切换 |

### 1.3 范围边界

| ✅ 覆盖 | ❌ 不覆盖 |
|---------|----------|
| 候选人沟通（消息收发、主动打招呼） | 自动发放 Offer |
| 简历筛选/解析/评分 | 职位发布/管理 |
| 面试安排与反馈 | |
| 招聘流程跟踪与状态管理 | |
| 多环节候选人评分（LLM 语义评分） | |

---

## 2. 整体架构

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          接入层 (未来扩展)                                │
│          Web Chat UI  │  飞书 Bot  │  企业微信 Bot  │  CLI             │
└──────────────────────────────┬──────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    LangGraph 编排引擎 (核心)                              │
│                                                                         │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │                          StateGraph                               │  │
│  │                                                                   │  │
│  │   ┌─────────┐     ┌──────────────┐     ┌──────────────────────┐   │  │
│  │   │  Entry  │────▶│ SceneRouter  │────▶│   ToolDispatcher     │   │  │
│  │   │  Node   │     │   Node       │     │   Node               │   │  │
│  │   └─────────┘     └──────┬───────┘     └──────────┬───────────┘   │  │
│  │                          │                        │               │  │
│  │              ┌───────────▼──────────┐             │               │  │
│  │              │   需要 LLM 评分?      │             │               │  │
│  │              └───┬────────────┬─────┘             │               │  │
│  │              Yes │            │ No                │               │  │
│  │         ┌────────▼──┐   ┌─────▼──────┐           │               │  │
│  │         │ScoreNode  │   │ResponseNode│◀──────────┘               │  │
│  │         │(LLM评分)   │   │(生成回复)   │                          │  │
│  │         └─────┬─────┘   └─────┬──────┘                          │  │
│  │               │              │                                    │  │
│  │               └──────┬───────┘                                    │  │
│  │                      │                                            │  │
│  │              ┌───────▼──────┐                                     │  │
│  │              │  需要下一轮?  │─── Yes ──▶ 回到 SceneRouter         │  │
│  │              └───────┬──────┘                                     │  │
│  │                      │ No                                         │  │
│  │              ┌───────▼──────┐                                     │  │
│  │              │    End       │                                     │  │
│  │              └──────────────┘                                     │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  State = { candidate_id, stage, conversation_history, resume, jd,       │
│            detected_scene, tool_results, pending_response }             │
└──────────┬──────────────────────────────────────┬───────────────────────┘
           │                                      │
           ▼                                      ▼
┌──────────────────────┐             ┌──────────────────────────────────┐
│   MCP Server (工具)   │             │       LLM Provider 层            │
│   · 候选人 CRUD       │             │                                  │
│   · 消息收发          │             │   ILLMProvider                   │
│   · 简历解析          │             │   ├─ chat()                      │
│   · 面试安排          │             │   ├─ scoreCandidate()            │
│   · 流程状态          │             │   ├─ matchJD()                   │
│   · 评分记录          │             │   └─ summarizeConversation()     │
│                      │             │           │                      │
│   全部 Mock 实现       │             │   ┌───────▼────────┐             │
│   接口签名预留真实对接  │             │   │ DeepSeekProvider│ ← 当前    │
└──────────────────────┘             │   └───────┬────────┘             │
                                     │           │                      │
                                     │   ┌───────▼────────┐             │
                                     │   │ OpenAI / Claude │ ← 未来    │
                                     │   │ ...             │            │
                                     │   └────────────────┘             │
                                     └──────────────────────────────────┘
```

### 2.1 分层职责

| 层 | 职责 | 不负责 |
|---|---|---|
| **接入层** | 用户交互界面（Web/Bot/CLI） | 不做业务逻辑 |
| **LangGraph 编排层** | 状态管理、节点调度、条件路由 | 不做具体 API 调用 |
| **MCP 工具层** | 暴露 BOSS 直聘操作接口，当前 Mock | 不做业务决策 |
| **LLM Provider 层** | 封装 LLM 调用（DeepSeek + 未来扩展） | 不做场景路由 |

---

## 3. LangGraph 状态机设计

### 3.1 State Schema（共享状态）

```python
# 贯穿整个 Graph 的数据结构

class AgentState(TypedDict):
    # ── 会话身份 ──
    candidate_id: str            # 候选人唯一标识
    hr_id: str                   # HR 操作者标识
    thread_id: str               # LangGraph 线程 ID

    # ── 候选人快照 ──
    candidate_name: str          # 候选人姓名
    resume_summary: dict         # 简历结构化摘要
    current_stage: str           # 当前招聘阶段
    stage_history: list[str]     # 阶段变更历史
    tags: list[str]              # HR 打的标签

    # ── 对话上下文 ──
    conversation: list[dict]     # 最近 N 条对话
    last_hr_input: str           # HR 最新输入（可选）

    # ── 场景识别结果 ──
    detected_scene: str          # 当前识别到的场景
    scene_confidence: float      # 场景识别置信度
    intent: str                  # HR/候选人表达的意图

    # ── 工具调用追踪 ──
    pending_tools: list[dict]    # 待执行的工具调用
    tool_results: dict           # 工具执行结果
    tool_call_log: list          # 本次会话的工具调用历史

    # ── LLM 评分结果 ──
    scores: dict                 # 各阶段评分记录
    match_result: dict           # JD 匹配结果

    # ── 最终输出 ──
    pending_response: str        # 待发送给 HR 的回复
    action_summary: str          # 本轮操作摘要
    error: Optional[str]         # 错误信息
```

### 3.2 枚举定义

```python
class Stage(str, Enum):
    NEW_GREETING        = "new_greeting"         # 新招呼
    COMMUNICATING       = "communicating"         # 沟通中
    RESUME_SENT         = "resume_sent"           # 已投递简历
    SCREENING           = "screening"             # 筛选中
    PENDING_INTERVIEW   = "pending_interview"     # 待面试
    INTERVIEWED         = "interviewed"           # 已面试
    OFFER_PENDING       = "offer_pending"         # 待发 Offer（仅标记）
    ELIMINATED          = "eliminated"            # 已淘汰

class SceneType(str, Enum):
    GREETING            = "greeting"              # 打招呼/破冰
    SALARY_TALK         = "salary_talk"           # 聊薪资待遇
    ASK_RESUME          = "ask_resume"            # 索要简历
    RESUME_SCREEN       = "resume_screen"         # 简历筛选/评分
    INTERVIEW_INVITE    = "interview_invite"      # 面试邀约
    INTERVIEW_FEEDBACK  = "interview_feedback"    # 面试反馈
    FOLLOW_UP           = "follow_up"             # 跟进催促
    OBJECTION_HANDLE    = "objection_handle"      # 异议处理
    INFO_QUERY          = "info_query"            # 候选人提问
    GENERAL_CHAT        = "general_chat"          # 一般闲聊

class IntentType(str, Enum):
    HR_ACTIVE           = "hr_active"             # HR 主动操作
    CANDIDATE_MSG       = "candidate_msg"         # 候选人发来消息
    SYSTEM_EVENT        = "system_event"          # 系统事件
```

### 3.3 节点定义

#### ① EntryNode

| 项目 | 说明 |
|------|------|
| **触发** | HR 输入 or 候选人新消息到达 |
| **职责** | 加载候选人状态、加载对话历史、合并新消息、检测首轮对话 |
| **工具** | `get_candidate_state()`, `get_conversation_history()` |
| **输出** | 更新 `conversation`, `candidate_*` 字段 |

#### ② SceneRouterNode ⭐ 核心决策

| 项目 | 说明 |
|------|------|
| **职责** | 输入 `current_stage` + 最近 N 条 `conversation`，调用 LLM 做场景识别 |
| **LLM Prompt** | 路由矩阵 + 当前状态 + 对话上下文 → `{scene_type, confidence, intent, reason}` |
| **低置信处理** | `confidence < 0.7` → 标记需要 HR 确认 |
| **输出** | `detected_scene`, `scene_confidence`, `intent` |

#### ③ ToolDispatcherNode

| 项目 | 说明 |
|------|------|
| **职责** | 根据 `(stage, scene)` 从路由矩阵查询工具列表、依次调用 MCP 工具、检查错误、判断是否触发阶段迁移 |
| **调用** | MCP 工具（当前全 Mock） |
| **输出** | `tool_results`, `tool_call_log`, 可能的 `current_stage` 变更 |

#### ④ ScoreNode

| 项目 | 说明 |
|------|------|
| **触发条件** | `scene ∈ {RESUME_SCREEN, INTERVIEW_FEEDBACK}` 且当前阶段支持评分 |
| **评分维度** | SCREENING → JD匹配度 + 简历综合评分；INTERVIEWED → 面试表现评分；其他 → 沟通意向评分 |
| **调用** | `LLMProvider.scoreCandidate()` / `matchJD()` |
| **输出** | `scores[stage]` 更新 |

#### ⑤ ResponseNode

| 项目 | 说明 |
|------|------|
| **职责** | 收集上下文、加载场景回复策略模板、调用 LLM 生成回复 |
| **特殊情况** | 低置信 → 附加"不确定场景，请确认"；需HR决策 → 列出选项 |
| **调用** | `LLMProvider.chat()` |
| **输出** | `pending_response`, `action_summary` |

#### ⑥ EndNode

| 项目 | 说明 |
|------|------|
| **职责** | 持久化 state、记录 audit log、返回 `pending_response` 给调用方 |

### 3.4 条件路由

**Edge A: 场景→工具映射**

```
                打招呼   聊薪资   要简历   筛简历   约面试   跟进   异议处理  信息咨询
new_greeting    [msg]    [msg]     —       —       —      —       —       [msg]
communicating   [msg]    [msg]   [msg]     —       —    [msg]   [msg]    [msg]
resume_sent      —        —       —     [scr]     —      —       —        —
screening        —        —       —     [scr]   [inv]    —       —        —
pending_intv     —        —       —       —     [inv]  [msg]     —        —
interviewed      —      [msg]     —     [scr]     —    [msg]     —        —

msg  = send_message / get_conversation
scr  = get_resume + scoreCandidate + matchJD
inv  = schedule_interview
```

**Edge B: 是否需要评分**

```
条件: scene ∈ {RESUME_SCREEN, INTERVIEW_FEEDBACK} 且 stage 支持评分
  → Yes → ScoreNode
  → No  → ResponseNode
```

**Edge C: 是否继续多轮**

```
条件: 存在未处理的系统事件 OR 多候选人批量操作 OR HR 显式要求继续
  → Yes → 回到 SceneRouterNode
  → No  → EndNode
```

---

## 4. LangGraph 运行时流程图（Mermaid）

### 4.1 完整节点流转图

```mermaid
flowchart TD
    START([每次调用开始<br/>HR输入 或 候选人新消息]) --> entry[① EntryNode]

    entry --> |"State更新:<br/>conversation<br/>candidate_*"| router[② SceneRouterNode]

    router --> |"LLM 场景识别<br/>输入: stage + conversation<br/>输出: scene_type, confidence, intent<br/><br/>State更新:<br/>detected_scene<br/>scene_confidence<br/>intent"| tools[③ ToolDispatcherNode]

    tools --> |"State更新:<br/>tool_results<br/>tool_call_log<br/>可能的 stage 变更"| check_score{需要 LLM 评分?}

    check_score --> |"✅ Yes<br/>scene ∈ {RESUME_SCREEN,<br/>INTERVIEW_FEEDBACK}<br/>且 stage 支持评分"| score[④ ScoreNode]

    check_score --> |"❌ No<br/>其他场景"| response[⑤ ResponseNode]

    score --> |"LLM 语义评分<br/>scoreCandidate() / matchJD()<br/><br/>State更新:<br/>scores[stage]<br/>match_result"| response

    response --> |"组合上下文 + 回复模板<br/>LLM 生成最终回复<br/><br/>State更新:<br/>pending_response<br/>action_summary"| check_continue{需要继续?}

    check_continue --> |"Yes<br/>系统事件 / 批量操作<br/>HR要求继续"| router

    check_continue --> |"No<br/>本轮结束"| endnode[⑥ EndNode]

    endnode --> |"持久化 state<br/>记录 audit log<br/>返回 pending_response"| DONE([调用结束])
```

### 4.2 节点内部详细流程

```mermaid
flowchart TD
    subgraph EntryNode["① EntryNode — 会话初始化"]
        e1[接收触发事件] --> e2[调用 MCP: get_candidate_state]
        e2 --> e3[调用 MCP: get_conversation_history]
        e3 --> e4[合并新消息到 conversation]
        e4 --> e5{首轮对话?}
        e5 --> |是| e6[初始化 State 所有字段]
        e5 --> |否| e7[增量更新 conversation]
        e6 --> e8[输出完整 State]
        e7 --> e8
    end

    subgraph SceneRouter["② SceneRouterNode — 场景识别"]
        r1[提取: current_stage + 最近N条conversation] --> r2[加载路由矩阵配置]
        r2 --> r3[构建场景识别 Prompt]
        r3 --> r4[调用 LLMProvider.chat]
        r4 --> r5{confidence ≥ 0.7?}
        r5 --> |是| r6[直接采用识别结果]
        r5 --> |否| r7[标记 needs_hr_confirm = true]
        r6 --> r8[更新 detected_scene / intent]
        r7 --> r8
    end

    subgraph ToolDispatcher["③ ToolDispatcherNode — 工具调度"]
        t1[读取: stage, scene] --> t2[查询路由矩阵]
        t2 --> t3{有匹配工具?}
        t3 --> |是| t4[依次调用 MCP 工具<br/>全部 Mock 返回]
        t3 --> |否| t5[返回空工具结果<br/>标记 unsupported_scene]
        t4 --> t6[收集 tool_results]
        t5 --> t6
        t6 --> t7{工具结果触发<br/>阶段迁移?}
        t7 --> |是| t8[更新 current_stage<br/>追加 stage_history]
        t7 --> |否| t9[状态不变]
        t8 --> t10[输出]
        t9 --> t10
    end

    subgraph ScoreNode["④ ScoreNode — LLM 语义评分"]
        s1[读取: resume + jd + stage + conversation] --> s2{评分类型?}
        s2 --> |SCREENING| s3[LLM: JD匹配度 + 综合评分]
        s2 --> |INTERVIEWED| s4[LLM: 面试表现 + 推荐度]
        s2 --> |其他| s5[LLM: 沟通意向评分]
        s3 --> s6[写入 scores[stage]<br/>写入 match_result]
        s4 --> s6
        s5 --> s6
    end

    subgraph ResponseNode["⑤ ResponseNode — 回复生成"]
        resp1[收集上下文:<br/>tool_results + scores +<br/>scene + conversation] --> resp2[加载场景回复策略模板]
        resp2 --> resp3[构建回复生成 Prompt]
        resp3 --> resp4[调用 LLMProvider.chat]
        resp4 --> resp5{特殊情况?}
        resp5 --> |低置信| resp6[附加: "场景不确定,请确认"]
        resp5 --> |需决策| resp7[列出 HR 选项]
        resp5 --> |正常| resp8[直接输出]
        resp6 --> resp9[写入 pending_response]
        resp7 --> resp9
        resp8 --> resp9
    end

    subgraph EndNode["⑥ EndNode — 收尾"]
        end1[持久化 State 到存储] --> end2[写入 audit log]
        end2 --> end3[返回 pending_response<br/>给调用方]
    end

    EntryNode --> SceneRouter
    SceneRouter --> ToolDispatcher
    ToolDispatcher --> ScoreNode
    ScoreNode --> ResponseNode
    ResponseNode --> EndNode
```

### 4.3 条件路由决策树

```mermaid
flowchart LR
    subgraph 路由A["Edge A: 场景→工具映射"]
        direction TB
        A_in["(stage, scene)"] --> A_matrix["查路由矩阵表"]
        A_matrix --> A_out["tools[]"]
    end

    subgraph 路由B["Edge B: 是否评分"]
        direction TB
        B_in["scene_type"] --> B_check{"scene ∈ {RESUME_SCREEN,<br/>INTERVIEW_FEEDBACK}<br/>且 stage 支持评分?"}
        B_check -->|"Yes"| B_score["→ ScoreNode"]
        B_check -->|"No"| B_resp["→ ResponseNode"]
    end

    subgraph 路由C["Edge C: 是否继续"]
        direction TB
        C_in["State"] --> C_check{"存在未处理系统事件<br/>或 批量操作<br/>或 HR要求继续?"}
        C_check -->|"Yes"| C_loop["→ SceneRouter<br/>(下一轮)"]
        C_check -->|"No"| C_end["→ EndNode"]
    end

    路由A -.-> 路由B -.-> 路由C
```

### 4.4 完整运行时示例场景

```mermaid
sequenceDiagram
    actor HR as HR 操作者
    participant CLI as 接入层
    participant Entry as ① EntryNode
    participant Router as ② SceneRouter
    participant Tools as ③ ToolDispatcher
    participant Score as ④ ScoreNode
    participant Resp as ⑤ ResponseNode
    participant End as ⑥ EndNode
    participant LLM as DeepSeek API
    participant MCP as MCP Server(Mock)

    HR->>CLI: "帮我看看张三的简历匹配度"

    CLI->>Entry: 触发 (hr_input)
    Entry->>MCP: get_candidate_state("zhangsan")
    MCP-->>Entry: {stage: "screening", name: "张三"}
    Entry->>MCP: get_conversation_history("zhangsan", 20)
    MCP-->>Entry: [{role:"candidate", content:"..."}, ...]
    Entry-->>Router: State 就绪

    Router->>LLM: chat(场景识别Prompt)
    LLM-->>Router: {scene:"resume_screen", confidence:0.92}
    Router-->>Tools: detected_scene=resume_screen

    Tools->>Tools: 查矩阵: (screening, resume_screen) → [get_resume, match_jd]
    Tools->>MCP: get_resume("zhangsan")
    MCP-->>Tools: {resume_text, parsed: {...}}
    Tools->>MCP: match_jd("zhangsan", "jd_001")
    MCP-->>Tools: {overall_score: 78, dimensions: {...}}
    Tools-->>Score: tool_results 就绪

    Score->>LLM: scoreCandidate(resume, jd, "screening", conversation)
    LLM-->>Score: {score:82, reasons:[...], highlights:[...]}
    Score-->>Resp: scores 就绪

    Resp->>Resp: 加载模板: resume_screen
    Resp->>LLM: chat(回复生成Prompt)
    LLM-->>Resp: "张三的简历匹配度分析..."
    Resp-->>End: pending_response 就绪

    End->>End: 持久化 state
    End-->>CLI: pending_response

    CLI-->>HR: "张三的简历匹配度分析：综合评分82分..."
```

---

## 5. 阶段 × 场景路由矩阵

以下矩阵定义在外部配置文件中（YAML/JSON），由 `ToolDispatcherNode` 加载。

| stage →<br/>↓ scene | new_greeting | communicating | resume_sent | screening | pending_intv | interviewed |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|
| **greeting** | msg | msg | — | — | — | — |
| **salary_talk** | msg | msg | — | — | — | msg |
| **ask_resume** | — | msg | — | — | — | — |
| **resume_screen** | — | — | scr | scr | — | scr |
| **interview_invite** | — | — | — | inv | inv | — |
| **follow_up** | — | msg | — | — | msg | msg |
| **objection_handle** | — | msg | — | — | — | — |
| **info_query** | msg | msg | — | — | — | — |
| **general_chat** | msg | msg | msg | msg | msg | msg |

**图例**: `msg` = send_message / get_conversation, `scr` = get_resume + scoreCandidate + matchJD, `inv` = schedule_interview, `—` = 不支持

---

## 6. MCP 工具接口定义（Mock）

### 6.1 候选人操作

| 工具名 | 参数 | 返回（Mock） |
|--------|------|-------------|
| `get_candidate_state` | `candidate_id: str` | `{stage, name, tags, stage_history}` |
| `search_candidates` | `filters: dict` | `[{candidate_id, name, stage, match_score}]` |
| `update_candidate_stage` | `candidate_id, new_stage` | `{success: true, old_stage, new_stage}` |
| `add_candidate_tag` | `candidate_id, tag` | `{success: true, tags: [...]}` |
| `get_candidate_resume` | `candidate_id` | `{resume_text, parsed: {edu, exp, skills}}` |

### 6.2 沟通操作

| 工具名 | 参数 | 返回（Mock） |
|--------|------|-------------|
| `send_message` | `candidate_id, content` | `{message_id, sent_at, status: "sent"}` |
| `get_conversation_history` | `candidate_id, limit` | `[{role, content, timestamp}]` |
| `send_greeting` | `candidate_id, template_id?` | `{message_id, sent_at}` |

### 6.3 简历操作

| 工具名 | 参数 | 返回（Mock） |
|--------|------|-------------|
| `parse_resume` | `resume_text_or_url` | `{structured_data: {edu, exp, skills}}` |
| `match_jd` | `resume_id, jd_id` | `{overall_score, dimensions: {skill, exp, edu}}` |
| `save_score` | `candidate_id, stage, score_data` | `{score_id, saved_at}` |

### 6.4 面试操作

| 工具名 | 参数 | 返回（Mock） |
|--------|------|-------------|
| `schedule_interview` | `candidate_id, time_slot, type` | `{interview_id, status: "scheduled"}` |
| `get_interview_feedback` | `interview_id` | `{feedback_text, ratings}` |
| `cancel_interview` | `interview_id, reason` | `{success: true}` |

### 6.5 流程操作

| 工具名 | 参数 | 返回（Mock） |
|--------|------|-------------|
| `get_pipeline_stats` | `hr_id, filters?` | `{total, by_stage: {...}}` |
| `get_stage_history` | `candidate_id` | `[{stage, entered_at, exited_at}]` |
| `get_upcoming_interviews` | `hr_id, date_range` | `[{interview_id, candidate_name, time}]` |

---

## 7. LLM Provider 层

### 7.1 接口抽象

```python
from abc import ABC, abstractmethod
from typing import TypedDict

class ScoreResult(TypedDict):
    score: int                # 0-100
    reasons: list[str]        # 评分理由
    highlights: list[str]     # 亮点
    concerns: list[str]       # 风险点

class MatchResult(TypedDict):
    match_score: int          # 0-100
    dimension_scores: dict    # 各维度分数

class ILLMProvider(ABC):
    @abstractmethod
    async def chat(self, messages: list[dict], **kwargs) -> str:
        """通用对话"""
        ...

    @abstractmethod
    async def score_candidate(
        self, resume: dict, jd: dict, stage: str, conversation: list[dict]
    ) -> ScoreResult:
        """多阶段候选人评分"""
        ...

    @abstractmethod
    async def match_jd(self, resume: dict, jd: dict) -> MatchResult:
        """JD 匹配度分析"""
        ...

    @abstractmethod
    async def summarize_conversation(self, messages: list[dict]) -> dict:
        """对话摘要"""
        ...
```

### 7.2 工厂模式

```python
class LLMProviderFactory:
    _providers = {
        "deepseek": DeepSeekProvider,
        "openai": OpenAIProvider,
        "claude": ClaudeProvider,
    }

    @classmethod
    def create(cls, name: str, config: dict) -> ILLMProvider:
        provider_cls = cls._providers.get(name)
        if not provider_cls:
            raise ValueError(f"Unknown provider: {name}")
        return provider_cls(**config)
```

---

## 8. 项目文件结构

```
D:/CC/
├── docs/
│   └── superpowers/
│       └── specs/
│           └── 2026-06-08-boss-zhipin-recruitment-agent-design.md   ← 本文档
│
├── src/
│   ├── graph/                  # LangGraph 编排引擎
│   │   ├── __init__.py
│   │   ├── state.py            # AgentState + 枚举定义
│   │   ├── nodes/
│   │   │   ├── __init__.py
│   │   │   ├── entry.py        # EntryNode
│   │   │   ├── scene_router.py # SceneRouterNode
│   │   │   ├── tool_dispatcher.py # ToolDispatcherNode
│   │   │   ├── score.py        # ScoreNode
│   │   │   ├── response.py     # ResponseNode
│   │   │   └── end.py          # EndNode
│   │   ├── edges.py            # 条件路由函数
│   │   └── graph.py            # StateGraph 构建 & 编译
│   │
│   ├── mcp_server/             # MCP 工具服务器
│   │   ├── __init__.py
│   │   ├── server.py           # MCP Server 入口
│   │   └── tools/
│   │       ├── __init__.py
│   │       ├── candidates.py   # 候选人操作工具 (Mock)
│   │       ├── communication.py # 沟通操作工具 (Mock)
│   │       ├── resume.py       # 简历操作工具 (Mock)
│   │       ├── interview.py    # 面试操作工具 (Mock)
│   │       └── pipeline.py     # 流程操作工具 (Mock)
│   │
│   ├── llm/                    # LLM Provider 层
│   │   ├── __init__.py
│   │   ├── base.py             # ILLMProvider 抽象类
│   │   ├── deepseek.py         # DeepSeekProvider
│   │   ├── openai.py           # OpenAIProvider (未来)
│   │   └── factory.py          # LLMProviderFactory
│   │
│   ├── config/                 # 配置 & 路由矩阵
│   │   ├── route_matrix.yaml   # 阶段×场景→工具 路由矩阵
│   │   ├── response_templates.yaml # 回复策略模板
│   │   └── settings.yaml       # 全局配置
│   │
│   └── cli.py                  # CLI 入口 (开发测试用)
│
├── tests/                      # 测试
│   ├── test_graph/
│   ├── test_mcp/
│   └── test_llm/
│
└── .claude/                    # Claude Code 配置 (已存在)
```

---

## 9. 设计决策记录

| # | 决策 | 选项 | 选择 | 理由 |
|---|------|------|------|------|
| 1 | 架构形态 | MCP / 独立服务 / Skill / 混合 | **混合** | MCP 做工具，Skill/配置做路由 |
| 2 | 功能范围 | 沟通→全流程→+数据分析 | **全流程（不含Offer/职位管理）** | 覆盖核心链路，保持范围可控 |
| 3 | BOSS直聘对接 | 浏览器自动化 / 抓包 / API | **API (先 Mock)** | 暂不需真实调用，接口预留 |
| 4 | 评分机制 | 规则驱动 / LLM语义 / 混合 | **LLM 语义评分** | 灵活，后续可叠加规则层 |
| 5 | 场景感知 | 会话驱动 / 手动触发 / 阶段驱动 / 混合 | **阶段 + 对话混合** | 最大化自动化与准确性 |
| 6 | 编排引擎 | Claude Code / Python自定义 / LangGraph | **LangGraph** | 状态机天然匹配招聘流程，LLM 无关，可视化调试 |
| 7 | 整体架构 | 集中路由 / 子Agent / 状态机规则 | **集中式路由 Skill + 配置** | 简单、LLM 强项、易于维护 |
| 8 | 主 LLM | DeepSeek | **DeepSeek** | 用户指定，Provider 接口保证可替换 |

---

## 10. 下一步

1. 审查并确认本文档中的设计
2. 进入实现计划阶段（`writing-plans` skill）
3. 按计划逐步实现：
   - Phase 1: 项目骨架 + State + 枚举
   - Phase 2: MCP Server Mock 工具
   - Phase 3: LangGraph 节点 + 路由
   - Phase 4: LLM Provider + DeepSeek 接入
   - Phase 5: 路由配置 + 回复模板
   - Phase 6: 集成测试 + 场景验证
