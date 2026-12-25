import asyncio
import threading

from agent.mcp_bridge import MCPBridge
from agent.runner import run_async


async def _add(a, b):
    await asyncio.sleep(0)
    return a + b


def test_run_async_returns_value_and_can_repeat():
    assert run_async(_add(2, 3)) == 5
    assert run_async(_add(3, 4)) == 7


def test_real_mcp_server_starts_from_a_worker_thread():
    """Mimics Streamlit: async code that spawns our MCP server, run in a non-main thread."""
    async def tool_names():
        async with MCPBridge() as bridge:
            return {t["function"]["name"] for t in await bridge.openai_tools()}

    out = []
    t = threading.Thread(target=lambda: out.append(run_async(tool_names())))
    t.start()
    t.join()
    assert out and "monthly_summary" in out[0] and "compare_months" in out[0]