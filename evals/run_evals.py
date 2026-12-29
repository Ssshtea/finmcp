import argparse
import asyncio
import json
import os
from datetime import datetime
from pathlib import Path

from agent.agent import Agent
from agent.llm import make_client
from agent.mcp_bridge import MCPBridge
from evals.cases import build_cases
from evals.hard_cases import build_hard_cases
from evals.scoring import score_case
from evals.fresh_cases import build_fresh_cases

RESULTS_DIR = Path(__file__).resolve().parent / "results"


def rate(records, key=None):
    rows = [r for r in records if key is None or key(r)]
    return sum(r["passed"] for r in rows) / len(rows) if rows else 0.0


def load_cases(suite):
    if suite == "core":
        return build_cases()
    if suite == "hard":
        return build_hard_cases()
    if suite == "fresh":
        return build_fresh_cases()
    return build_cases() + build_hard_cases() + build_fresh_cases()


async def run(args):
    if args.provider:
        os.environ["LLM_PROVIDER"] = args.provider
    cases = load_cases(args.suite)
    if args.only:
        cases = [c for c in cases if c.id in args.only or c.category in args.only]
    client, model, provider = make_client()
    print(f"Provider: {provider} | model: {model} | suite: {args.suite} | "
          f"{len(cases)} cases | label: {args.label}\n")

    records = []
    try:
        async with MCPBridge() as bridge:
            tools = await bridge.openai_tools()
            info = await bridge.read_info()
            agent = Agent(client, model, bridge, tools, info)

            for i, case in enumerate(cases, 1):
                agent.reset()  # every case starts with no memory
                rec = {"id": case.id, "category": case.category, "split": case.split,
                       "question": case.question}
                tag = f"[{i}/{len(cases)}] {case.id}"
                try:
                    res = await agent.ask(case.question)
                except Exception as e:
                    rec.update(error=f"{type(e).__name__}: {e}", passed=False,
                               failures=["infrastructure error"], answer="", tools=[],
                               steps=0, tokens=0, tool_ok=False)
                    print(f"{tag}: ERROR {rec['error'][:150]}")
                else:
                    names = [t.name for t in res.tool_calls]
                    passed, failures, tool_ok = score_case(case, res.answer, names)
                    rec.update(error=None, passed=passed, failures=failures,
                               answer=res.answer, tools=names, steps=res.steps,
                               tokens=res.prompt_tokens + res.completion_tokens,
                               tool_ok=tool_ok, hit_step_limit=res.hit_step_limit)
                    if passed:
                        print(f"{tag}: PASS")
                    elif case.split == "heldout" and not args.reveal:
                        print(f"{tag}: FAIL (held-out, details hidden)")
                    else:
                        print(f"{tag}: FAIL | {'; '.join(failures)}")
                        print(f"      tools={names} answer={res.answer[:220]!r}")
                records.append(rec)
                await asyncio.sleep(args.delay)  # stay under free-tier rate limits
    finally:
        await client.close()

    n = len(records)
    errors = sum(1 for r in records if r["error"])
    by_cat = {}
    for r in records:
        p, t = by_cat.get(r["category"], (0, 0))
        by_cat[r["category"]] = (p + r["passed"], t + 1)

    summary = {
        "label": args.label, "suite": args.suite, "provider": provider, "model": model,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "total": n, "passed": sum(r["passed"] for r in records), "errors": errors,
        "pass_rate": rate(records),
        "dev_rate": rate(records, lambda r: r["split"] == "dev"),
        "heldout_rate": rate(records, lambda r: r["split"] == "heldout"),
        "tool_match_rate": sum(r["tool_ok"] for r in records) / n if n else 0.0,
        "avg_steps": sum(r["steps"] for r in records) / n if n else 0.0,
        "avg_tokens": sum(r["tokens"] for r in records) / n if n else 0.0,
        "by_category": {k: {"passed": p, "total": t} for k, (p, t) in by_cat.items()},
    }

    splits = ""
    if any(r["split"] != "fresh" for r in records):
        splits = f"dev {summary['dev_rate']:.0%} | held-out {summary['heldout_rate']:.0%} | "
    print(f"\nPassed {summary['passed']}/{n} ({summary['pass_rate']:.0%}) | {splits}"
          f"tool match {summary['tool_match_rate']:.0%}")
    print(f"avg {summary['avg_steps']:.1f} steps, {summary['avg_tokens']:.0f} tokens per question"
          f" | infrastructure errors: {errors}")
    for k, (p, t) in sorted(by_cat.items()):
        print(f"  {k:<16} {p}/{t}")
    if errors > 2:
        print("\nMore than 2 infrastructure errors (rate limits?). Re-run later before trusting this score.")

    RESULTS_DIR.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = RESULTS_DIR / f"{stamp}_{provider}_{args.label}.json"
    out.write_text(json.dumps({**summary, "cases": records}, indent=2))
    print(f"\nSaved {out}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--label", default="run", help="name for this run, e.g. baseline-1")
    p.add_argument("--suite", default="core", choices=["core", "hard", "all", "fresh"])
    p.add_argument("--provider", help="gemini or groq (overrides LLM_PROVIDER)")
    p.add_argument("--only", nargs="*", help="case ids or categories to run")
    p.add_argument("--delay", type=float, default=2.0, help="seconds between questions")
    p.add_argument("--reveal", action="store_true", help="show held-out failure details")
    p.add_argument("--timeout", type=float, default=240.0, help="max seconds per question")
    asyncio.run(run(p.parse_args()))


if __name__ == "__main__":
    main()