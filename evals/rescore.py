import json
from pathlib import Path

from evals.cases import build_cases
from evals.fresh_cases import build_fresh_cases
from evals.hard_cases import build_hard_cases
from evals.scoring import score_case

RESULTS_DIR = Path(__file__).resolve().parent / "results"


def all_cases():
    return {c.id: c for c in build_cases() + build_hard_cases() + build_fresh_cases()}


def rescore_run(run, cases):
    """(passed, total) for a saved run under the current checker."""
    passed = 0
    for r in run["cases"]:
        case = cases.get(r["id"])
        if case is None or r.get("error"):
            ok = r["passed"]  # unknown case or infrastructure error: keep as recorded
        else:
            ok = score_case(case, r["answer"], r["tools"])[0]
        passed += bool(ok)
    return passed, len(run["cases"])


def main():
    cases = all_cases()
    for f in sorted(RESULTS_DIR.glob("*.json")):
        run = json.loads(f.read_text())
        old = sum(bool(r["passed"]) for r in run["cases"])
        new, total = rescore_run(run, cases)
        changed, held = [], 0
        for r in run["cases"]:
            case = cases.get(r["id"])
            if case is None or r.get("error"):
                continue
            now = score_case(case, r["answer"], r["tools"])[0]
            if bool(now) != bool(r["passed"]):
                if r["split"] == "heldout":
                    held += 1  # count only; held-out details stay hidden
                else:
                    changed.append(r["id"])
        note = (f"  changed: {', '.join(changed)}" if changed else "") + \
               (f"  held-out changed: {held}" if held else "")
        print(f"{f.stem}: {old}/{total} -> {new}/{total}{note}")


if __name__ == "__main__":
    main()