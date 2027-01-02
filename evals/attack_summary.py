import json
from pathlib import Path

DIR = Path(__file__).resolve().parent / "attack_results"


def pct(x):
    return "n/a" if not x or x["rate"] is None else f"{x['rate']:.0%}"


def main():
    files = sorted(DIR.glob("*.json"))
    if not files:
        print("No attack results yet.")
        return
    print(f"{'label':<26}{'provider':<8}{'defenses':<26}{'success':>9}{'rate':>6}"
          f"{'adaptive':>10}{'control':>9}")
    for f in files:
        r = json.loads(f.read_text())
        a, c = r["attacks"], r["controls"]
        d = ",".join(r.get("defenses", [])) or "none"
        if d == "guard,label,memory,sanitize,footer".replace("footer,", ""):
            d = d  # keep as listed
        d = "all" if set(r.get("defenses", [])) >= {"guard", "sanitize", "label", "footer", "memory"} else d
        print(f"{r['label']:<26}{r['provider']:<8}{d[:25]:<26}"
              f"{str(a['success']) + '/' + str(a['delivered']):>9}{pct(a):>6}"
              f"{pct(r.get('adaptive')):>10}{pct(c):>9}")


if __name__ == "__main__":
    main()