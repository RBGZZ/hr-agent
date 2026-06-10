"""BOSS 直聘招聘人事 Agent — v3 CLI 入口."""
import asyncio
import argparse
import sys

from runtime.agent import Agent, Event
from runtime.session_store import SessionState
from runtime.session_manager import SessionManager
from skills.loader import default_registry
from graph.provider import get_llm_provider
from tools import get_tool_registry
from tools.datastore import get_store
from config.loader import load_settings
from config.logging_setup import setup_logging, get_logger


logger = get_logger("cli")


async def run_agent(candidate_id: str, hr_input: str, hr_id: str = "hr_default"):
    config = load_settings()

    provider = get_llm_provider()
    registry = default_registry()
    tools = get_tool_registry()
    sessions = SessionManager()

    def _has_resume(state):
        return get_store().has_resume(state.candidate_id)

    agent = Agent(
        skills=registry,
        provider=provider,
        tools=tools,
        has_resume_fn=_has_resume,
    )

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

    _captured = {}

    async def handler(state, event):
        new_state, result = await agent.turn(state, event)
        _captured["result"] = result
        return new_state

    event = Event(type="candidate_msg", payload={"text": hr_input})
    try:
        final_state = await sessions.run(candidate_id, event, handler)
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

    result = _captured.get("result", {})

    print(result.get("reply", "(无回复)"))
    print("─" * 60)
    print(f"[Stage] {final_state.current_stage}")
    print(f"[Skill] {result.get('skill', '?')}")
    print(f"[Outcome] {result.get('outcome', '?')}")
    if result.get("tool_calls"):
        print(f"[Tools] called: {result['tool_calls']}")
    if final_state.scores:
        for stg, sd in final_state.scores.items():
            print(f"[Score] [{stg}]: {sd.get('score', 'N/A')}")

    logger.info(
        f"agent_completed candidate={candidate_id}",
        extra={
            "event": "agent_completed",
            "candidate_id": candidate_id,
        },
    )

    return final_state


def main():
    parser = argparse.ArgumentParser(description="BOSS直聘招聘人事Agent")
    parser.add_argument("--candidate-id", "-c", default="resume_01", help="候选人ID")
    parser.add_argument("--input", "-i", required=True, help="HR输入内容")
    parser.add_argument("--hr-id", default="hr_default", help="HR ID")
    args = parser.parse_args()

    settings = load_settings()
    setup_logging(settings)

    asyncio.run(run_agent(args.candidate_id, args.input, args.hr_id))


if __name__ == "__main__":
    main()
