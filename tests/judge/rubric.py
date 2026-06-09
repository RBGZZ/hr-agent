"""Rubric definitions for each LLM method evaluation."""
import yaml
from pathlib import Path

_DATA_DIR = Path(__file__).parent.parent / "test_data"
_TEMPLATES_PATH = Path(__file__).parent.parent.parent / "src" / "config" / "response_templates.yaml"


def _load_templates() -> dict:
    with open(_TEMPLATES_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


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
    """Build scene-specific rubric from response_templates.yaml."""
    templates = _load_templates()
    scene_template = templates.get("templates", {}).get(scene, {})
    return {
        "must_include": scene_template.get("must_include", []),
        "tone": scene_template.get("tone", "专业"),
        "guide": scene_template.get("guide", ""),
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
