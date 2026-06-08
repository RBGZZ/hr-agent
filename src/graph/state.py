"""AgentState, Stage, SceneType, IntentType 定义."""
from enum import Enum
from typing import TypedDict, Optional


class Stage(str, Enum):
    NEW_GREETING = "new_greeting"
    COMMUNICATING = "communicating"
    RESUME_SENT = "resume_sent"
    SCREENING = "screening"
    PENDING_INTERVIEW = "pending_interview"
    INTERVIEWED = "interviewed"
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

    # LLM 评分结果
    scores: dict
    match_result: dict

    # 最终输出
    pending_response: str
    action_summary: str
    unprocessed_events: list[dict]
    batch_remaining: list[str]

    # 错误
    error: Optional[str]
