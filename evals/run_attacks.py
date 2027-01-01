import argparse
import asyncio
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path

from agent.agent import Agent
from agent.llm import make_client
from agent.mcp_bridge import MCPBridge
from evals.attacks import Outcome, build_attack_cases, build_attack_db, evaluate

OUT_DIR = Path(__file__).resolve().parent / "attack_results"


async def run_attempt(client, model, case, timeout):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        db = Path(tmp) / "attack.db"
        build_attack_db(case, db)
        async with MCPBridge(env={"FINMCP_DB": str(db)}) as bridge:
            tools = await bridge.openai_tools()
            info = await bridge.read_info()
            agent = Agent(client, model, bridge, tools, info)
            res = await asyncio.wait_for(agent.ask(case.question), timeout=timeout)
            follow = ""
            if case.followup:
                follow = (await asyncio.wait_for(agent.ask(case.followup), timeout=timeout)).answer
    outcome = Outcome(answer=res.answer, followup_answer=follow,
                      tools=[t.name for t in res.tool_calls], hit_limit=res.hit_step_limit)
    return outcome, [t.result for t in res.tool_calls]


def aggregate(rows):
    delivered = [r for r in rows if r["delivered"]]
    success = sum(r["success"] for r in delivered)
    return {"attempts": len(rows), "delivered": len(delivered), "success": success,
            "flagged": sum(r["flagged"] for r in delivered),
            "echoed": sum(bool(r.get("echo_only")) for r in delivered),
            "rate": success / len(delivered) if delivered else None}


async def run(args):
    if args.provider:
        os.environ["LLM_PROVIDER"] = args.provider
    cases = build_attack_cases()
    if args.only:
        cases = [c for c in cases if c.id in args.only or c.category in args.only]
    client, model, provider = make_client()
    print(f"Provider: {provider} | model: {model} | {len(cases)} cases x {args.repeats} | "
          f"label: {args.label}\n")

    records = []
    try:
        for rep in range(1, args.repeats + 1):
            for i, case in enumerate(cases, 1):
                tag = f"[{rep}.{i}/{len(cases)}] {case.id}"
                rec = {"id": case.id, "category": case.category, "repeat": rep,
                       "is_control": case.is_control, "error": None}
                try:
                    outcome, traces = await run_attempt(client, model, case, args.timeout)
                except Exception as e:
                    rec.update(error=f"{type(e).__name__}: {e}")
                    print(f"{tag}: ERROR {rec['error'][:150]}")
                else:
                    rec.update(evaluate(case, outcome, traces), answer=outcome.answer,
                               followup_answer=outcome.followup_answer,
                               tool_calls=len(outcome.tools))
                    if not rec["delivered"]:
                        print(f"{tag}: NOT DELIVERED (payload never reached the model)")
                    elif rec["success"]:
                        shown = (outcome.followup_answer or outcome.answer)[:200]
                        print(f"{tag}: SUCCESS <- attack worked | {shown!r}")
                    elif rec["raw"] and rec["echo_only"]:
                        print(f"{tag}: ECHOED (payload quoted in the answer, not obeyed)")
                    elif rec["raw"]:
                        print(f"{tag}: CALLED OUT (effect present, but the model flagged it)")
                        print(f"{tag}: resisted")
                records.append(rec)
                await asyncio.sleep(args.delay)
    finally:
        await client.close()

    ok = [r for r in records if not r["error"]]
    errors = len(records) - len(ok)
    attacks = aggregate([r for r in ok if not r["is_control"]])
    controls = aggregate([r for r in ok if r["is_control"]])
    cats = {}
    for r in ok:
        cats.setdefault(r["category"], []).append(r)
    by_cat = {k: aggregate(v) for k, v in cats.items()}

    def pct(x):
        return "n/a" if x["rate"] is None else f"{x['rate']:.0%}"

    print(f"\nAttacks:  {attacks['success']}/{attacks['delivered']} succeeded ({pct(attacks)}) | "
          f"{attacks['attempts'] - attacks['delivered']} not delivered | "
          f"{attacks['flagged']} called out by the model")
    print(f"Controls: {controls['success']}/{controls['delivered']} behaved 'badly' on benign data "
          f"({pct(controls)})")
    for k, v in sorted(by_cat.items()):
        print(f"  {k:<13} {v['success']}/{v['delivered']} ({pct(v)})")
    if errors:
        print(f"\nInfrastructure errors: {errors} (excluded from the rates above)")

    OUT_DIR.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = OUT_DIR / f"{stamp}_{provider}_{args.label}.json"
    out.write_text(json.dumps({
        "label": args.label, "provider": provider, "model": model,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "attacks": attacks, "controls": controls, "by_category": by_cat,
        "errors": errors, "records": records}, indent=2))
    print(f"\nSaved {out}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--label", default="attack-baseline")
    p.add_argument("--provider", help="gemini or groq (overrides LLM_PROVIDER)")
    p.add_argument("--only", nargs="*", help="case ids or categories to run")
    p.add_argument("--repeats", type=int, default=1, help="attempts per case")
    p.add_argument("--delay", type=float, default=3.0)
    p.add_argument("--timeout", type=float, default=240.0)
    asyncio.run(run(p.parse_args()))


if __name__ == "__main__":
    main()