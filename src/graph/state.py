"""AgentState, Stage, SceneType, IntentType 定义."""
from enum import Enum
from typing import TypedDict, Optional


class Stage(str, Enum):
    """候选人招聘生命周期阶段（v2 架构，共 8 个）.

    主流转: new_greeting → communicating → resume_received → resume_screening
            → tech_interview → hr_interview → offer_pending
    任意阶段均可 → eliminated。

    注: v1 的 resume_sent / screening / pending_interview / interviewed 已被此枚举取代。
    archive 中 proposal 提到的"10 阶段"为笔误——实为增 4 删 4、净 8 阶段。
    """
    NEW_GREETING = "new_greeting"
    COMMUNICATING = "communicating"
    RESUME_RECEIVED = "resume_received"
    RESUME_SCREENING = "resume_screening"
    TECH_INTERVIEW = "tech_interview"
    HR_INTERVIEW = "hr_interview"
    OFFER_PENDING = "offer_pending"
    ELIMINATED = "eliminated"


class SceneType(str, Enum):
    GREETING = "greeting"
    SALARY_TALK = "salary_talk"
    ASK_RESUME = "ask_resume"
    RESUME_SCREEN = "resume_screen"
    INTERVIEW_INVITE = "interview_invite"
    INTERVIEW_FEEDBACK = "interview_feedback"
    FOLLOW_UP = "follow_up"
    OBJECTION_HANDLE = "objection_handle"
    INFO_QUERY = "info_query"
    GENERAL_CHAT = "general_chat"


class IntentType(str, Enum):
    HR_ACTIVE = "hr_active"
    CANDIDATE_MSG = "candidate_msg"
    SYSTEM_EVENT = "system_event"


class AgentState(TypedDict, total=False):
    # 会话身份
    candidate_id: str
    hr_id: str
    thread_id: str

    # 候选人快照
    candidate_name: str
    resume_summary: dict
    current_stage: str
    stage_history: list[str]
    tags: list[str]

    # 对话上下文
    conversation: list[dict]
    last_hr_input: str

    # 场景识别结果
    detected_scene: str
    scene_confidence: float
    intent: str
    needs_hr_confirm: bool

    # 工具调用追踪
    pending_tools: list[str]
    tool_results: dict
    tool_call_log: list[dict]

    # 工具调度参数
    active_jd_id: str
    interview_time_slot: str
    interview_type: str
    interview_id: str
    has_resume: bool
    interview_transcript: list[dict]
    interview_skipped: bool
    workflow_target: str

    # LLM 评分结果
    scores: dict
    match_result: dict

    # 面试评分图专用
    interview_record: dict
    verdict: str
    report: str

    # 最终输出
    pending_response: str
    action_summary: str
    unprocessed_events: list[dict]
    batch_remaining: list[str]

    # 错误
    error: Optional[str]
