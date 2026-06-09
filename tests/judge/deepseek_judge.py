"""DeepSeekJudge — uses DeepSeek API as the evaluation judge."""
import json
import os
from openai import AsyncOpenAI
from judge.base import IJudge
from judge.verdict import JudgeVerdict, DimensionResult


JUDGE_SYSTEM_PROMPT = """你是一位专业的LLM输出质量评估专家。请对被评估系统的输出进行多维度评判。

返回严格的 JSON 格式（不要包含其他文字）：
{
  "verdict": "pass" | "fail" | "borderline",
  "score": 0-100的整数,
  "dimensions": {
    "<维度名>": {"pass": true/false, "reason": "评判理由"}
  },
  "issues": ["发现的具体问题"],
  "suggestions": ["改进建议"]
}"""


class DeepSeekJudge(IJudge):
    """DeepSeek API as Judge for LLM output evaluation."""

    def __init__(self):
        api_key = os.getenv("DEEPSEEK_API_KEY")
        if not api_key:
            raise ValueError("DEEPSEEK_API_KEY environment variable not set")
        self._client = AsyncOpenAI(
            api_key=api_key,
            base_url="https://api.deepseek.com/v1",
        )
        self._model = "deepseek-chat"

    async def _call_judge(self, system_prompt: str, user_prompt: str) -> dict:
        """Call DeepSeek API and parse JSON response."""
        response = await self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.1,
        )
        content = response.choices[0].message.content
        return self._extract_json(content)

    @staticmethod
    def _extract_json(text: str) -> dict:
        """Extract JSON from LLM response (handles markdown code blocks)."""
        text = text.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            lines = lines[1:] if lines[0].startswith("```") else lines
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            text = "\n".join(lines)
        return json.loads(text)

    def _build_dimensions(self, raw_dims: dict) -> dict[str, DimensionResult]:
        """Convert raw dimension dict to DimensionResult objects."""
        result = {}
        for name, data in raw_dims.items():
            result[name] = DimensionResult(
                pass_=data.get("pass", False),
                reason=data.get("reason", ""),
            )
        return result

    async def evaluate_response(
        self, response: str, scene: str, stage: str,
        candidate_name: str, rubric: dict,
    ) -> JudgeVerdict:
        dims_desc = "\n".join(
            f"- {name} (权重{w['weight']}): {w['description']}"
            for name, w in rubric.get("dimensions", {}).items()
        )
        must = rubric.get("must_include", [])
        forbidden = rubric.get("forbidden_patterns", [])

        user_prompt = f"""评估以下招聘助手回复：

场景：{scene}
阶段：{stage}
候选人：{candidate_name}

必须包含的要素：{must}
禁止内容模式：{forbidden}
预期语气：{rubric.get('tone', '专业')}

被评估的回复：
---
{response}
---

评估维度：
{dims_desc}

请根据以上标准评判这段回复的质量。"""

        raw = await self._call_judge(JUDGE_SYSTEM_PROMPT, user_prompt)
        return JudgeVerdict(
            verdict=raw.get("verdict", "borderline"),
            score=raw.get("score", 0),
            dimensions=self._build_dimensions(raw.get("dimensions", {})),
            issues=raw.get("issues", []),
            suggestions=raw.get("suggestions", []),
        )

    async def evaluate_scene_route(
        self, route_result: dict, stage: str,
        conversation: list[dict], expected_scene: str | None = None,
    ) -> JudgeVerdict:
        expected_hint = (
            f"期望场景：{expected_scene}" if expected_scene
            else "无预定义期望场景"
        )
        user_prompt = f"""评估以下场景路由结果：

阶段：{stage}
对话上下文：{json.dumps(conversation, ensure_ascii=False)}
{expected_hint}

路由结果：
- scene_type: {route_result.get('scene_type')}
- confidence: {route_result.get('confidence')}
- intent: {route_result.get('intent')}
- reason: {route_result.get('reason')}

评判维度：
- scene_type合理性(0.60)：场景识别是否与对话内容和阶段匹配
- confidence合理性(0.25)：置信度与输入歧义程度是否匹配
- intent合理性(0.15)：意图判断是否正确"""

        raw = await self._call_judge(JUDGE_SYSTEM_PROMPT, user_prompt)
        return JudgeVerdict(
            verdict=raw.get("verdict", "borderline"),
            score=raw.get("score", 0),
            dimensions=self._build_dimensions(raw.get("dimensions", {})),
            issues=raw.get("issues", []),
            suggestions=raw.get("suggestions", []),
        )

    async def evaluate_score(
        self, score_result: dict, resume: dict, jd: dict, stage: str,
        expected_range: tuple[int, int] | None = None,
    ) -> JudgeVerdict:
        range_hint = (
            f"期望评分范围：{expected_range[0]}-{expected_range[1]}"
            if expected_range else "无预定义范围"
        )
        user_prompt = f"""评估以下候选人评分结果：

阶段：{stage}
{range_hint}

简历摘要：{json.dumps(resume, ensure_ascii=False)[:500]}
JD摘要：{json.dumps(jd, ensure_ascii=False)[:500]}

评分结果：
- score: {score_result.get('score')}
- reasons: {score_result.get('reasons')}
- highlights: {score_result.get('highlights')}
- concerns: {score_result.get('concerns')}

评判维度：
- score_range(0.30)：分数是否与实际匹配度一致
- reasons_relevance(0.30)：理由是否基于真实简历/JD内容
- highlights_quality(0.20)：亮点是否准确
- concerns_quality(0.20)：风险点是否客观"""

        raw = await self._call_judge(JUDGE_SYSTEM_PROMPT, user_prompt)
        return JudgeVerdict(
            verdict=raw.get("verdict", "borderline"),
            score=raw.get("score", 0),
            dimensions=self._build_dimensions(raw.get("dimensions", {})),
            issues=raw.get("issues", []),
            suggestions=raw.get("suggestions", []),
        )
