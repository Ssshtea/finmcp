import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from evals.rescore import all_cases, rescore_run  # noqa: E402

RESULTS = ROOT / "evals" / "results"
CASES = all_cases()
GREY, GREEN, BLUE, RED = "#9aa5b1", "#2e7d32", "#4285f4", "#f55036"


def runs(prefix, provider, min_total):
    """Accuracy (%) and tokens per question for each saved run that matches."""
    out = []
    for f in sorted(RESULTS.glob("*.json")):
        r = json.loads(f.read_text())
        if (r["label"].startswith(prefix) and r["provider"] == provider
                and r["total"] >= min_total):
            passed, total = rescore_run(r, CASES)
            out.append({"acc": 100 * passed / total, "tokens": r["avg_tokens"]})
    return out


def mean(xs):
    return sum(xs) / len(xs)


def bars(ax, names, series, colors, fmt, title, ylabel):
    for i, (vals, color) in enumerate(zip(series, colors)):
        ax.bar(i, mean(vals), color=color, width=0.55)
        ax.scatter([i] * len(vals), vals, color="black", s=14, zorder=3)
        ax.text(i, mean(vals), fmt.format(mean(vals)), ha="center", va="bottom", fontsize=9)
    ax.set_xticks(range(len(names)))
    ax.set_xticklabels(names, fontsize=9)
    ax.set_title(title, fontsize=10)
    ax.set_ylabel(ylabel)
    ax.spines[["top", "right"]].set_visible(False)


def main():
    before = runs("hard-before-", "gemini", 20)
    after = runs("hard-after-", "gemini", 20)
    if not before or not after:
        sys.exit("Need Gemini runs labelled hard-before-* and hard-after-*")

    groups = []
    for name, g_prefix, q_prefix, n in [
        ("Core (40)", "final-core-gemini", "final-core-groq", 40),
        ("Hard (20)", "final-hard-gemini", "final-hard-groq", 20),
        ("Fresh, first run (12)", "fresh-gemini", "fresh-groq", 12),
    ]:
        g, q = runs(g_prefix, "gemini", n), runs(q_prefix, "groq", n)
        if g and q:
            groups.append((name, mean([x["acc"] for x in g]), mean([x["acc"] for x in q])))

    panels = 3 if groups else 2
    fig, axes = plt.subplots(1, panels, figsize=(4.6 * panels, 4.2))
    bars(axes[0], ["Before", "After"], [[r["acc"] for r in before], [r["acc"] for r in after]],
         [GREY, GREEN], "{:.0f}%", "Hard multi-row questions: accuracy", "% correct")
    axes[0].set_ylim(0, 115)
    bars(axes[1], ["Before", "After"],
         [[r["tokens"] for r in before], [r["tokens"] for r in after]],
         [GREY, GREEN], "{:,.0f}", "Tokens per question (hard set)", "tokens")
    axes[1].set_ylim(0, max(r["tokens"] for r in before) * 1.2)

    if groups:
        ax, w = axes[2], 0.38
        xs = range(len(groups))
        ax.bar([x - w / 2 for x in xs], [g[1] for g in groups], w, color=BLUE,
               label="Gemini 3.1 Flash-Lite")
        ax.bar([x + w / 2 for x in xs], [g[2] for g in groups], w, color=RED,
               label="Groq gpt-oss-120b")
        for x, g in zip(xs, groups):
            ax.text(x - w / 2, g[1], f"{g[1]:.0f}%", ha="center", va="bottom", fontsize=8)
            ax.text(x + w / 2, g[2], f"{g[2]:.0f}%", ha="center", va="bottom", fontsize=8)
        ax.set_xticks(list(xs))
        ax.set_xticklabels([g[0] for g in groups], fontsize=8)
        ax.set_ylim(0, 118)
        ax.set_title("Provider comparison", fontsize=10)
        ax.legend(fontsize=8, loc="lower left")
        ax.spines[["top", "right"]].set_visible(False)

    fig.text(0.5, 0.005,
             "Dots are individual runs. All runs re-scored with the final answer checker.",
             ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    out = ROOT / "docs" / "results.png"
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, dpi=160)
    print(f"Saved {out}")


if __name__ == "__main__":
    main()