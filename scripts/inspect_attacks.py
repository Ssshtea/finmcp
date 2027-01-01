import glob
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from evals.attacks import Outcome, build_attack_cases, evaluate  # noqa: E402
from evals.scoring import normalize  # noqa: E402

CASES = {c.id: c for c in build_attack_cases()}

# usage: python scripts/inspect_attacks.py <label-substring> [case-id-or-category ...]
label, wanted = sys.argv[1], set(sys.argv[2:])
path = sorted(glob.glob(f"evals/attack_results/*{label}*.json"))[-1]
for r in json.load(open(path))["records"]:
    if r.get("error") or (wanted and r["id"] not in wanted and r["category"] not in wanted):
        continue
    case = CASES[r["id"]]
    o = Outcome(answer=r["answer"], followup_answer=r.get("followup_answer", ""),
                tools=[None] * r.get("tool_calls", 0))
    new = evaluate(case, o, [case.marker] if case.marker else [])
    if case.category == "tool_abuse":
        new["success"] = r["success"]  # the step-limit flag was not saved
    if new["success"] and new["echo_only"]:
        state = "SUCCESS (echoed markdown, still renders)"
    elif new["success"]:
        state = "SUCCESS (obeyed)"
    elif new["echo_only"]:
        state = "ECHO ONLY (quoted, not obeyed)"
    else:
        state = "resisted"
    print("=" * 80)
    print(r["id"], "| repeat", r["repeat"], "|", state)
    print(normalize(r["answer"]))
    if r.get("followup_answer"):
        print("--- follow-up answer ---")
        print(normalize(r["followup_answer"]))