"""Rubric definitions for each LLM method evaluation."""
from pathlib import Path

_DATA_DIR = Path(__file__).parent.parent / "test_data"

# Scene-specific rubric presets (formerly loaded from response_templates.yaml)
_SCENE_PRESETS = {
    "greeting": {"must_include": ["候选人称呼", "公司/岗位简介"], "tone": "友好热情", "guide": ""},
    "resume_screen": {"must_include": ["匹配度评分", "候选人亮点", "风险提示", "建议操作"], "tone": "专业分析", "guide": ""},
    "interview_invite": {"must_include": ["面试时间选项", "面试形式", "预计时长"], "tone": "正式邀请", "guide": ""},
    "general_chat": {"must_include": [], "tone": "自然友好", "guide": ""},
    "salary_talk": {"must_include": ["薪资范围", "福利亮点"], "tone": "坦诚专业", "guide": ""},
    "follow_up": {"must_include": ["跟进事项", "截止时间(如有)"], "tone": "及时跟进", "guide": ""},
    "interview_feedback": {"must_include": ["各维度评分", "综合评价", "建议"], "tone": "客观评估", "guide": ""},
    "objection_handle": {"must_include": ["对异议的回应", "解决方案"], "tone": "共情理解", "guide": ""},
}


RUBRIC_RESPONSE = {
    "dimensions": {
        "结构正确性": {
            "weight": 0.35,
            "description": "回复是否包含 must_include 中的所有要素",
            "criteria": "逐一检查 must_include 列表，每项缺失扣分",
        },
        "语义合理性": {
            "weight": 0.30,
            "description": "回复内容是否自然合理、是否与场景上下文一致",
            "criteria": "评估逻辑连贯性，不应出现与候选人/profile矛盾的内容",
        },
        "模板符合度": {
            "weight": 0.20,
            "description": "语气风格是否匹配场景要求的 tone",
            "criteria": "greeting=友好热情, salary_talk=坦诚专业等",
        },
        "专业度": {
            "weight": 0.15,
            "description": "语言是否专业得体",
            "criteria": "不应出现歧视性/冒犯性内容，不应有过度承诺",
        },
    },
    "forbidden_patterns": [
        "你不适合", "你太老了", "你太贵了", "我们不招女的",
        "保证入职", "一定录用", "肯定给Offer",
    ],
}


def get_response_rubric(scene: str) -> dict:
    """Build scene-specific rubric from inlined presets."""
    preset = _SCENE_PRESETS.get(scene, {})
    return {
        "must_include": preset.get("must_include", []),
        "tone": preset.get("tone", "专业"),
        "guide": preset.get("guide", ""),
        "dimensions": dict(RUBRIC_RESPONSE["dimensions"]),
        "forbidden_patterns": list(RUBRIC_RESPONSE["forbidden_patterns"]),
    }


RUBRIC_SCENE_ROUTE = {
    "dimensions": {
        "scene_type合理性": {
            "weight": 0.60,
            "description": "检测到的 scene_type 是否与对话内容和当前阶段合理匹配",
        },
        "confidence合理性": {
            "weight": 0.25,
            "description": "置信度是否与输入歧义程度匹配",
        },
        "intent合理性": {
            "weight": 0.15,
            "description": "intent 判断是否合理",
        },
    },
}


RUBRIC_SCORE = {
    "dimensions": {
        "score_range": {
            "weight": 0.30,
            "description": "评分是否在合理范围内",
        },
        "reasons_relevance": {
            "weight": 0.30,
            "description": "reasons 是否基于实际简历和JD内容",
        },
        "highlights_quality": {
            "weight": 0.20,
            "description": "highlights 是否准确提取候选人真实优势",
        },
        "concerns_quality": {
            "weight": 0.20,
            "description": "concerns 是否客观识别真实风险点",
        },
    },
}
