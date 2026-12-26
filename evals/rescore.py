import json
from pathlib import Path

from evals.cases import build_cases
from evals.scoring import score_case

RESULTS_DIR = Path(__file__).resolve().parent / "results"


def main():
    cases = {c.id: c for c in build_cases()}
    for f in sorted(RESULTS_DIR.glob("*.json")):
        run = json.loads(f.read_text())
        old = new = 0
        changed_dev, changed_held = [], 0
        for r in run["cases"]:
            case = cases.get(r["id"])
            if case is None or r.get("error"):
                now = r["passed"]  # unknown case or infrastructure error: keep as is
            else:
                now, _, _ = score_case(case, r["answer"], r["tools"])
            old += bool(r["passed"])
            new += bool(now)
            if bool(now) != bool(r["passed"]):
                if r["split"] == "dev":
                    changed_dev.append(r["id"])
                else:
                    changed_held += 1  # count only, held-out details stay hidden
        note = ""
        if changed_dev:
            note += f"  dev changed: {', '.join(changed_dev)}"
        if changed_held:
            note += f"  held-out changed: {changed_held}"
        print(f"{f.stem}: {old}/{len(run['cases'])} -> {new}/{len(run['cases'])}{note}")


if __name__ == "__main__":
    main()