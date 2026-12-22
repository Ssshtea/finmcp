import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = str(Path(__file__).resolve().parent.parent / "server.py")


async def main():
    params = StdioServerParameters(command=sys.executable, args=[SERVER])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            print("Tools:", [t.name for t in tools.tools])

            for name, args in [
                ("monthly_summary", {"month": "2026-10"}),
                ("find_subscriptions", {}),
                ("find_anomalies", {}),
                ("monthly_summary", {"month": "October"}),  # bad input on purpose
            ]:
                result = await session.call_tool(name, args)
                print(f"\n--- {name} {args} (error={result.isError}) ---")
                for block in result.content:
                  print(block.text[:600])


asyncio.run(main())