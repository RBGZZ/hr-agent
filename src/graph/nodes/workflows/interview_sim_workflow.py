"""InterviewSimWorkflow — DeepSeek(面试官) ↔ Qwen(候选人) 多轮模拟面试."""
import os, json
from openai import AsyncOpenAI
from graph.state import AgentState
from tools.datastore import get_store
from config.logging_setup import get_logger

logger = get_logger("graph.interview_sim")


async def interview_sim_workflow_node(state: AgentState) -> AgentState:
    ds_key = os.getenv("DEEPSEEK_API_KEY")
    qw_key = os.getenv("QWEN_API_KEY")
    if os.getenv("LLM_PROVIDER") == "mock" or os.getenv("SKIP_INTERVIEW_SIM") == "true" or (not ds_key or not qw_key):
        logger.warning("interview_sim skipped — mock/skip flag/API keys missing")
        return {"interview_transcript": [], "interview_skipped": True}

    interviewer = AsyncOpenAI(api_key=ds_key, base_url="https://api.deepseek.com/v1")
    candidate_llm = AsyncOpenAI(
        api_key=qw_key,
        base_url=os.getenv("QWEN_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
    )

    cid = state.get("candidate_id", "")
    store = get_store()
    resume = store.get_resume(cid)
    jd_id = state.get("active_jd_id", "jd_01")
    jd = store.get_jd(jd_id)
    itype = state.get("interview_type", "tech")

    system_prompt = _build_prompt(itype, resume, jd)
    transcript = []
    max_rounds = 8

    for rnd in range(max_rounds):
        # Interviewer asks
        q_response = await interviewer.chat.completions.create(
            model="deepseek-chat", temperature=0.7,
            messages=[{"role": "system", "content": system_prompt}] +
                     [{"role": m["role"], "content": m["content"]} for m in transcript[-6:]])
        question = q_response.choices[0].message.content
        transcript.append({"role": "assistant", "content": question, "timestamp": "now"})

        if "DONE" in question.upper():
            break

        # Candidate answers
        a_response = await candidate_llm.chat.completions.create(
            model="qwen-plus", temperature=0.8,
            messages=[{"role": "system", "content": _candidate_prompt(resume)},
                      {"role": "user", "content": question}])
        answer = a_response.choices[0].message.content
        transcript.append({"role": "user", "content": answer, "timestamp": "now"})

    logger.info(f"interview_sim candidate={cid} type={itype} rounds={len(transcript)//2}", extra={
        "event": "interview_sim", "candidate_id": cid, "rounds": len(transcript)//2,
    })

    return {"interview_transcript": transcript}


def _build_prompt(itype: str, resume: dict, jd: dict) -> str:
    if itype == "tech":
        return f"""你是技术面试官。请逐轮提问评估候选人的技术深度。当信息足够时，在最后一条消息输出 DONE。
候选人简历: {json.dumps(resume, ensure_ascii=False)[:1000]}
岗位JD: {json.dumps(jd, ensure_ascii=False)[:500]}"""
    return f"""你是HR面试官。请考察候选人的软技能、职业规划、文化匹配。信息足够时输出 DONE。
候选人简历: {json.dumps(resume, ensure_ascii=False)[:500]}
岗位JD: {json.dumps(jd, ensure_ascii=False)[:500]}"""


def _candidate_prompt(resume: dict) -> str:
    return f"""你是候选人，请根据简历内容自然地回答面试官的问题。
你的简历: {json.dumps(resume, ensure_ascii=False)[:1500]}"""
