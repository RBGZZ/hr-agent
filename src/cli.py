"""BOSS 直聘 Agent - 自动化测试 CLI 入口"""
import asyncio
import argparse
import json
import sys

import websockets

SERVER_URL = "ws://localhost:8080/ws/chat"


async def run_test(candidate_id: str, scenario: str, message: str = ""):
    url = f"{SERVER_URL}/{candidate_id}"
    async with websockets.connect(url) as ws:
        text = message or f"[TEST:{scenario}] 你好，请帮我看看简历匹配度"
        await ws.send(json.dumps({"type": "hr_input", "content": text}))
        # Wait for turn_result (agent response)
        while True:
            raw = await asyncio.wait_for(ws.recv(), timeout=30)
            msg = json.loads(raw)
            if msg.get("type") == "turn_result":
                stage = msg.get("stage", "?")
                outcome = msg.get("outcome", "?")
                reply = msg.get("reply", "")[:120]
                print(f"[{scenario}] candidate={candidate_id}")
                print(f"  stage={stage}  outcome={outcome}  skill={msg.get('skill','?')}")
                print(f"  reply={reply}")
                if msg.get("tool_calls"):
                    for tc in msg["tool_calls"]:
                        print(f"  tool: {tc.get('name','?')} -> {tc.get('result_summary','')[:60]}")
                return msg


def main():
    parser = argparse.ArgumentParser(description="BOSS 直聘 Agent 自动化测试")
    parser.add_argument("--candidate-id", "-c", default="resume_01")
    parser.add_argument("--test-scenario", "-t", default="screen_check")
    parser.add_argument("--message", "-m", default="")
    args = parser.parse_args()
    asyncio.run(run_test(args.candidate_id, args.test_scenario, args.message))


if __name__ == "__main__":
    main()
