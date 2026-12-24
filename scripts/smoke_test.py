import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import AnyUrl

SERVER = str(Path(__file__).resolve().parent.parent / "server.py")

CALLS = [
    ("monthly_summary", {"month": "2026-10"}),
    ("compare_months", {"month": "2026-10", "baseline_month": "2026-09"}),
    ("find_subscriptions", {}),
    ("find_anomalies", {}),
    # bad inputs on purpose, each should give error=True with a clear message
    ("monthly_summary", {"month": "October"}),
    ("search_transactions", {"category": "crypto"}),
    ("search_transactions", {"limit": 9999}),
    ("search_transactions", {"start_date": "2026-02-30"}),
        ("monthly_summary", {"month": "2027-03"}),                  # should be error=True
    ("search_transactions", {"min_amount": 5000, "limit": 5}),  # should return rows
]


async def main():
    params = StdioServerParameters(command=sys.executable, args=[SERVER])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            print("Tools:", [t.name for t in tools.tools])

            for name, args in CALLS:
                result = await session.call_tool(name, args)
                print(f"\n--- {name} {args} (error={result.isError}) ---")
                for block in result.content:
                    print(block.text[:400])

            res = await session.read_resource(AnyUrl("finmcp://info"))
            print("\n--- resource finmcp://info ---")
            print(res.contents[0].text)


asyncio.run(main())