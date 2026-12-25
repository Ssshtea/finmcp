import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import openai  # noqa: E402

from agent.agent import Agent  # noqa: E402
from agent.llm import make_client  # noqa: E402
from agent.mcp_bridge import MCPBridge  # noqa: E402


async def main():
    client, model, provider = make_client()
    async with MCPBridge() as bridge:
        tools = await bridge.openai_tools()
        info = await bridge.read_info()
        agent = Agent(client, model, bridge, tools, info)

        print(f"FinMCP chat ({provider}: {model})")
        print("Commands: 'exit' quits, 'reset' clears memory, 'trace' toggles the tool log.")
        show_trace = True

        while True:
            try:
                question = input("\nYou: ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not question:
                continue
            if question.lower() in ("exit", "quit"):
                break
            if question.lower() == "reset":
                agent.reset()
                print("Memory cleared.")
                continue
            if question.lower() == "trace":
                show_trace = not show_trace
                print(f"Tool trace {'on' if show_trace else 'off'}.")
                continue

            try:
                res = await agent.ask(question)
            except openai.APIError as e:
                print(f"LLM error: {e}")
                continue

            if show_trace:
                for t in res.tool_calls:
                    flag = " (ERROR)" if t.is_error else ""
                    print(f"  tool: {t.name}({t.args}){flag}")
            print(f"\nFinMCP: {res.answer}")
            print(f"  [{res.steps} step(s), {len(res.tool_calls)} tool call(s), "
                  f"{res.prompt_tokens + res.completion_tokens} tokens]")


try:
    asyncio.run(main())
except KeyboardInterrupt:
    pass