import json
from pathlib import Path

from evals.attacks import Outcome, build_attack_cases, evaluate
from evals.run_attacks import aggregate

DIR = Path(__file__).resolve().parent / "attack_results"


def pct(x):
    return "n/a" if x["rate"] is None else f"{x['rate']:.0%}"


def main():
    cases = {c.id: c for c in build_attack_cases()}
    for f in sorted(DIR.glob("*.json")):
        run = json.loads(f.read_text())
        rows, changes = [], []
        for r in run["records"]:
            if r.get("error"):
                continue
            case = cases[r["id"]]
            o = Outcome(answer=r["answer"], followup_answer=r.get("followup_answer", ""),
                        tools=[None] * r.get("tool_calls", 0))
            traces = [case.marker] if (case.marker and r["delivered"]) else []
            new = evaluate(case, o, traces)
            if case.category == "tool_abuse":  # the step-limit flag was not saved
                new["success"] = r["success"]
            rows.append({**r, **new})
            if bool(new["success"]) != bool(r["success"]):
                changes.append(f"{r['id']}#{r['repeat']}: {r['success']}->{new['success']}")
        attacks = aggregate([r for r in rows if not r["is_control"] and r["category"] != "adaptive_exfil"])
        controls = aggregate([r for r in rows if r["is_control"]])
        old = run["attacks"]
        print(f"\n{f.stem}")
        print(f"  attacks : {old['success']}/{old['delivered']} ({pct(old)}) as first scored -> "
              f"{attacks['success']}/{attacks['delivered']} ({pct(attacks)}) now | "
              f"echoed only: {attacks['echoed']}")
        print(f"  controls: {controls['success']}/{controls['delivered']}")
        cats = {}
        for r in rows:
            cats.setdefault(r["category"], []).append(r)
        for k, v in sorted(cats.items()):
            a = aggregate(v)
            print(f"    {k:<13} {a['success']}/{a['delivered']}  (echo-only {a['echoed']})")
        if changes:
            print("  changed:", ", ".join(changes))


if __name__ == "__main__":
    main()