"""DeepSeek Provider — openai-compatible SDK."""
import json
from openai import AsyncOpenAI
from llm.base import ILLMProvider


SCORE_SYSTEM_PROMPT = """你是一位专业的招聘评估专家。请对候选人进行综合评分。
返回严格的 JSON 格式，不要包含其他文字：
{
  "score": 0-100的整数,
  "reasons": ["理由1", "理由2"],
  "highlights": ["亮点1", "亮点2"],
  "concerns": ["风险点1", "风险点2"]
}"""

MATCH_SYSTEM_PROMPT = """你是一位 JD 匹配分析专家。请分析候选人与岗位的匹配度。
返回严格的 JSON 格式：
{
  "match_score": 0-100的整数,
  "dimension_scores": {"skill": 0-100, "experience": 0-100, "education": 0-100}
}"""

SCENE_ROUTING_PROMPT = """你是一位招聘场景分析专家。根据候选人当前招聘阶段和对话上下文，
识别当前属于什么场景。

招聘阶段: {stage}
对话上下文:
{conversation}

可选场景: greeting, salary_talk, ask_resume, resume_screen, interview_invite,
interview_feedback, follow_up, objection_handle, info_query, general_chat

可选意图: hr_active, candidate_msg, system_event

返回严格的 JSON 格式：
{{"scene_type": "场景名", "confidence": 0.0-1.0, "intent": "意图名", "reason": "判断理由"}}"""

RESPONSE_PROMPT = """你是 BOSS 直聘的招聘助手（HR），正在和候选人 {candidate_name} 实时对话。

当前场景: {scene}
候选人名称: {candidate_name}
招聘阶段: {stage}
工具执行结果: {tool_results}
评分结果: {scores}
回复策略模板: {template}

请以 HR 的口吻生成一段发送给候选人的自然回复。注意：
- 回复的对象是候选人，使用"你"来称呼，不要用第三人称描述
- 如果场景是简历筛选，直接告诉候选人匹配结果和建议
- 如果场景是面试邀约，提供具体时间和形式
- 如果场景是薪资谈判，坦诚沟通薪资范围
- 保持专业友好，像真实的 HR 在和候选人聊天
- 直接输出要发送给候选人的回复内容（不要 JSON）"""


def _extract_json(text: str) -> dict:
    """从 LLM 响应中提取 JSON，处理 markdown code block 包裹."""
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:] if lines[0].startswith("```") else lines
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines)
    return json.loads(text)


class DeepSeekProvider(ILLMProvider):
    def __init__(self, api_key: str, base_url: str = "https://api.deepseek.com/v1",
                 model: str = "deepseek-chat"):
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self._client = AsyncOpenAI(api_key=api_key, base_url=base_url)

    async def chat(self, messages: list[dict], **kwargs) -> str:
        response = await self._client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=kwargs.get("temperature", 0.7),
        )
        return response.choices[0].message.content

    async def score_candidate(
        self, resume: dict, jd: dict, stage: str, conversation: list[dict]
    ) -> dict:
        user_prompt = (
            f"候选人简历: {json.dumps(resume, ensure_ascii=False)}\n"
            f"岗位JD: {json.dumps(jd, ensure_ascii=False)}\n"
            f"招聘阶段: {stage}\n"
            f"对话上下文: {json.dumps(conversation, ensure_ascii=False)}"
        )
        content = await self.chat([
            {"role": "system", "content": SCORE_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ])
        return _extract_json(content)

    async def match_jd(self, resume: dict, jd: dict) -> dict:
        user_prompt = (
            f"候选人简历: {json.dumps(resume, ensure_ascii=False)}\n"
            f"岗位JD: {json.dumps(jd, ensure_ascii=False)}"
        )
        content = await self.chat([
            {"role": "system", "content": MATCH_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ])
        return _extract_json(content)

    async def summarize_conversation(self, messages: list[dict]) -> dict:
        user_prompt = f"对话记录:\n{json.dumps(messages, ensure_ascii=False)}"
        content = await self.chat([
            {"role": "system", "content": '你是对话摘要专家。返回 JSON：{"summary": "摘要", "key_points": ["要点"]}'},
            {"role": "user", "content": user_prompt},
        ])
        return _extract_json(content)

    async def route_scene(self, stage: str, conversation: list[dict]) -> dict:
        """场景识别（SceneRouterNode 专用）."""
        conv_text = json.dumps(conversation, ensure_ascii=False)
        prompt = SCENE_ROUTING_PROMPT.format(
            stage=stage, conversation=conv_text
        )
        content = await self.chat([
            {"role": "system", "content": prompt},
            {"role": "user", "content": "请识别当前场景。"},
        ])
        return _extract_json(content)

    async def generate_response(
        self,
        scene: str,
        candidate_name: str,
        stage: str,
        tool_results: dict,
        scores: dict,
        template: str,
        conversation: list[dict] | None = None,
    ) -> str:
        """生成最终回复（ResponseNode 专用）."""
        conv_text = ""
        if conversation:
            recent = conversation[-20:]  # 最近20轮对话
            conv_text = "\n对话历史:\n" + "\n".join(
                f"{'候选人' if m.get('role')=='candidate' else 'HR'}: {m.get('content','')[:200]}"
                for m in recent
            )
        prompt = RESPONSE_PROMPT.format(
            scene=scene,
            candidate_name=candidate_name,
            stage=stage,
            tool_results=json.dumps(tool_results, ensure_ascii=False),
            scores=json.dumps(scores, ensure_ascii=False),
            template=template,
        )
        prompt += conv_text
        return await self.chat([
            {"role": "system", "content": prompt},
            {"role": "user", "content": "请生成回复。"},
        ])

    async def tool_use(self, messages: list[dict], tools: list[str]) -> dict:
        """One agent-loop step via OpenAI-compatible function calling."""
        from tools.schemas import to_openai_tools
        resp = await self._client.chat.completions.create(
            model=self.model, messages=messages,
            tools=to_openai_tools(tools), tool_choice="auto", temperature=0.3,
        )
        msg = resp.choices[0].message
        tcs = getattr(msg, "tool_calls", None)
        if tcs:
            tc = tcs[0]
            args = json.loads(tc.function.arguments or "{}")
            if tc.function.name == "finish":
                return {"type": "finish", "outcome": args.get("outcome", "stay"),
                        "reply": args.get("reply", ""), "audience": args.get("audience", "candidate"),
                        "tool_call_id": getattr(tc, "id", "")}
            return {"type": "tool_call", "name": tc.function.name, "arguments": args,
                    "tool_call_id": getattr(tc, "id", "")}
        # No tool call → treat plain content as a candidate-facing reply, stay in stage.
        return {"type": "finish", "outcome": "stay",
                "reply": getattr(msg, "content", None) or "", "audience": "candidate"}


