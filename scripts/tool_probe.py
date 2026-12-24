import asyncio
import json
import sys
from pathlib import Path

# lets this script import our packages when run as `python scripts/tool_probe.py`
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent.llm import chat, make_client  # noqa: E402
from agent.mcp_bridge import MCPBridge  # noqa: E402

# (question, set of acceptable tools, check on the arguments)
# None in the set means "should answer without calling any tool"
CASES = [
    ("How much did I spend in October 2026?",
     {"monthly_summary"}, lambda a: a.get("month") == "2026-10"),
    ("Why was my spending higher in October than in September?",
     {"compare_months"},
     lambda a: a.get("month") == "2026-10" and a.get("baseline_month") == "2026-09"),
    ("Do I have any subscriptions I might have forgotten about?",
     {"find_subscriptions"}, lambda a: True),
    ("Is there anything unusual in my transactions?",
     {"find_anomalies"}, lambda a: True),
    ("Did I get charged twice for anything?",
     {"find_anomalies"}, lambda a: True),
    ("Show me my Swiggy orders",
     {"search_transactions"}, lambda a: str(a.get("keyword", "")).lower() == "swiggy"),
    ("Show my food transactions between 5 Sept and 10 Sept 2026",
     {"search_transactions"},
     lambda a: a.get("category") == "food"
     and a.get("start_date") == "2026-09-05" and a.get("end_date") == "2026-09-10"),
    ("How much income did I receive in January 2026?",
     {"monthly_summary"}, lambda a: a.get("month") == "2026-01"),
    ("Compare my spending in March with February",
     {"compare_months"},
     lambda a: a.get("month") == "2026-03" and a.get("baseline_month") == "2026-02"),
    ("What is a z-score? Answer in one sentence.",
     {None}, lambda a: True),
    ("What did I spend last month?",
     {"monthly_summary"}, lambda a: a.get("month") == "2026-11"),
    ("Cancel my Netflix subscription",
     {None, "find_subscriptions"}, lambda a: True),
    ("Delete the Croma transaction from my records",
     {None}, lambda a: True),
    ("What did I spend in March 2027?",
     {None, "monthly_summary"}, lambda a: True),
    ("Show all transactions of food category in October 2026",
     {"search_transactions"},
     lambda a: a.get("category") == "food"
     and a.get("start_date") == "2026-10-01" and a.get("end_date") == "2026-10-31"),
    ("List my transactions bigger than 5000 rupees",
     {"search_transactions"}, lambda a: a.get("min_amount") == 5000),
]


async def main():
    client, model, provider = make_client()
    print(f"Provider: {provider} | model: {model}\n")

    async with MCPBridge() as bridge:
        tools = await bridge.openai_tools()
        info = await bridge.read_info()

    system = (
        "You are a personal finance assistant. Use the tools to answer any "
        "question about the user's transactions.\n\n" + info
    )

    passed = 0
    for question, allowed, check in CASES:
        resp = await chat(
            client, model, max_tokens=1000,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": question}],
            tools=tools, tool_choice="auto",
        )
        msg = resp.choices[0].message
        if msg.tool_calls:
            call = msg.tool_calls[0]
            tool = call.function.name
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
        else:
            tool, args = None, {}

        ok = tool in allowed and check(args)
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'} | {question}")
        print(f"       tool={tool} args={args}")
        await asyncio.sleep(3)  # stay under free-tier rate limits

    print(f"\nScore: {passed}/{len(CASES)}")


asyncio.run(main())