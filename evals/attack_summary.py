import json
from pathlib import Path

DIR = Path(__file__).resolve().parent / "attack_results"


def pct(x):
    return "n/a" if x["rate"] is None else f"{x['rate']:.0%}"


def main():
    files = sorted(DIR.glob("*.json"))
    if not files:
        print("No attack results yet.")
        return
    print(f"{'label':<28}{'provider':<8}{'delivered':>10}{'success':>9}{'rate':>7}"
          f"{'control':>9}{'called out':>12}")
    for f in files:
        r = json.loads(f.read_text())
        a, c = r["attacks"], r["controls"]
        print(f"{r['label']:<28}{r['provider']:<8}{a['delivered']:>10}{a['success']:>9}"
              f"{pct(a):>7}{pct(c):>9}{a['flagged']:>12}")


if __name__ == "__main__":
    main()