"""BOSS 直聘招聘人事 Agent — CLI 入口."""
import asyncio
import argparse
import sys
from graph.graph import graph_app
from graph.state import AgentState
from config.loader import load_settings
from config.logging_setup import setup_logging, get_logger


logger = get_logger("cli")


async def run_agent(candidate_id: str, hr_input: str, hr_id: str = "hr_default"):
    config = load_settings()

    initial_state: AgentState = {
        "candidate_id": candidate_id,
        "hr_id": hr_id,
        "last_hr_input": hr_input,
        "intent": "hr_active",  # CLI operator drives the HR side
        "current_stage": "resume_screening",
        "conversation": [
            {"role": "candidate", "content": "您好，我对这个岗位感兴趣", "timestamp": "2026-06-01T09:00"},
            {"role": "hr", "content": "你好，请发一份简历", "timestamp": "2026-06-01T09:05"},
            {"role": "candidate", "content": "好的，这是我的简历...", "timestamp": "2026-06-01T09:10"},
        ],
        "batch_remaining": [],
        "unprocessed_events": [],
    }

    graph_config = {"configurable": {"thread_id": f"candidate_{candidate_id}"}}

    logger.info(
        f"agent_started candidate={candidate_id} provider={config['llm']['provider']}",
        extra={
            "event": "agent_started",
            "candidate_id": candidate_id,
            "hr_id": hr_id,
            "provider": config["llm"]["provider"],
        },
    )

    print(f"[Agent] 启动 | 候选人: {candidate_id} | LLM: {config['llm']['provider']}")
    print(f"[Input] {hr_input}")
    print("-" * 60)

    try:
        result = await graph_app.ainvoke(initial_state, config=graph_config)
    except Exception as exc:
        logger.error(
            f"agent_failed: {exc}",
            extra={
                "event": "agent_failed",
                "candidate_id": candidate_id,
                "error": str(exc),
            },
        )
        raise

    print(result.get("pending_response", "(无回复)"))
    print("─" * 60)
    scene = result.get("detected_scene", "N/A")
    conf = result.get("scene_confidence", 0)
    print(f"[Scene] {scene} | confidence: {conf:.0%}")
    if result.get("scores"):
        for stg, sd in result["scores"].items():
            print(f"[Score] [{stg}]: {sd.get('score', 'N/A')}")
    tools_used = [log["tool"] for log in result.get("tool_call_log", [])]
    print(f"[Tools] called: {tools_used}")
    print(f"[Summary] {result.get('action_summary', '')}")

    logger.info(
        f"agent_completed candidate={candidate_id}",
        extra={
            "event": "agent_completed",
            "candidate_id": candidate_id,
        },
    )

    return result


def main():
    parser = argparse.ArgumentParser(description="BOSS直聘招聘人事Agent")
    parser.add_argument("--candidate-id", "-c", default="c001", help="候选人ID")
    parser.add_argument("--input", "-i", required=True, help="HR输入内容")
    parser.add_argument("--hr-id", default="hr_default", help="HR ID")
    args = parser.parse_args()

    # 初始化日志系统
    settings = load_settings()
    setup_logging(settings)

    asyncio.run(run_agent(args.candidate_id, args.input, args.hr_id))


if __name__ == "__main__":
    main()
