import json
from pathlib import Path

RESULTS_DIR = Path(__file__).resolve().parent / "results"


def main():
    files = sorted(RESULTS_DIR.glob("*.json"))
    if not files:
        print("No results yet.")
        return
    print(f"{'label':<22}{'provider':<8}{'model':<26}{'pass':>6}{'dev':>6}{'held':>6}"
          f"{'tools':>7}{'err':>5}{'tokens':>8}")
    for f in files:
        r = json.loads(f.read_text())
        print(f"{r['label']:<22}{r['provider']:<8}{r['model'][:25]:<26}"
              f"{r['pass_rate']:>6.0%}{r['dev_rate']:>6.0%}{r['heldout_rate']:>6.0%}"
              f"{r['tool_match_rate']:>7.0%}{r['errors']:>5}{r['avg_tokens']:>8.0f}")


if __name__ == "__main__":
    main()