import asyncio
import sys

from agent.agent import Agent
from agent.llm import make_client
from agent.mcp_bridge import MCPBridge


def run_async(coro):
    """Run a coroutine to completion on its own fresh event loop. Safe from any thread."""
    if sys.platform == "win32":
        loop = asyncio.ProactorEventLoop()  # the loop type that can start subprocesses
    else:
        loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        try:
            loop.run_until_complete(loop.shutdown_asyncgens())
        finally:
            loop.close()


async def _ask(question, history):
    client, model, provider = make_client()
    try:
        async with MCPBridge() as bridge:
            tools = await bridge.openai_tools()
            info = await bridge.read_info()
            agent = Agent(client, model, bridge, tools, info)
            agent.history = list(history)  # memory lives in the UI session
            result = await agent.ask(question)
            return result, agent.history, f"{provider}: {model}"
    finally:
        await client.close()


def answer_question(question, history):
    """Synchronous entry point for the UI. Returns (result, new_history, model_label)."""
    return run_async(_ask(question, history))