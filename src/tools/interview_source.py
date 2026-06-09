"""Dev-only interview source: produce an InterviewRecord and save it to the store.

Production replaces this with a real interviewer's submitted feedback — the
InterviewRecord contract is identical, so downstream scoring is unchanged.
"""
import os
import uuid
from tools.datastore import get_store, InterviewRecord

_CANNED = {
    "tech": [
        {"role": "assistant", "content": "请介绍一个你做过的有挑战的技术项目。"},
        {"role": "user", "content": "我主导过订单系统的高并发改造，用 Redis 削峰 + 分库分表。"},
        {"role": "assistant", "content": "分库分表的路由键怎么选的？"},
        {"role": "user", "content": "按用户 ID 哈希，热点用户单独加缓存层。"},
    ],
    "hr": [
        {"role": "assistant", "content": "你期望的团队氛围是怎样的？"},
        {"role": "user", "content": "扁平、能快速试错，重视代码评审与知识共享。"},
    ],
}


async def generate_mock_interview(candidate_id: str, interview_type: str = "tech") -> InterviewRecord:
    iid = f"int_{uuid.uuid4().hex[:6]}"
    transcript = list(_CANNED.get(interview_type, _CANNED["tech"]))

    # When real keys exist and sim isn't skipped, a live DeepSeek<->Qwen sim could fill
    # the transcript here. MVP keeps the canned path deterministic for dev/tests.
    if os.getenv("SKIP_INTERVIEW_SIM") != "true" and os.getenv("DEEPSEEK_API_KEY") and os.getenv("QWEN_API_KEY"):
        pass  # live sim hook (out of MVP scope) — canned transcript used as-is

    rec = InterviewRecord(candidate_id=candidate_id, interview_id=iid,
                          interview_type=interview_type, transcript=transcript)
    get_store().save_interview_record(rec)
    return rec
