import csv
import json
import random
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

random.seed(42)  # same data every run, so evals stay stable

START, END = date(2026, 1, 1), date(2026, 11, 30)

# category: (merchants, (min amount, max amount))
CATS = {
    "food": (["Swiggy", "Zomato", "Chai Point", "Local Dhaba"], (80, 450)),
    "groceries": (["BigBasket", "D-Mart"], (200, 1500)),
    "transport": (["Uber", "Ola", "Fuel Station"], (60, 600)),
    "shopping": (["Amazon", "Flipkart"], (300, 3000)),
    "bills": (["Airtel Recharge", "Electricity Board"], (299, 1200)),
}
WEIGHTS = [5, 2, 3, 1, 0.5]

# name, amount, day of month. CloudNotes Pro is the "forgotten" subscription.
SUBS = [("Netflix", 649, 5), ("Spotify", 119, 10),
        ("Gym Membership", 1500, 15), ("CloudNotes Pro", 299, 20)]

rows = []  # (date, description, amount, type, category)
d = START
while d <= END:
    if d.day == 1:
        rows.append((d, "Monthly Allowance", 30000, "credit", "income"))
    for name, amt, day in SUBS:
        if d.day == day:
            rows.append((d, f"{name.upper()} SUBSCRIPTION", -amt, "debit", "subscriptions"))
    if random.random() < 0.6:
        cat = random.choices(list(CATS), weights=WEIGHTS)[0]
        merchants, (lo, hi) = CATS[cat]
        amt = round(random.uniform(lo, hi), 2)
        desc = f"UPI/{random.choice(merchants)}/{random.randint(100000, 999999)}"
        rows.append((d, desc, -amt, "debit", cat))
    d += timedelta(days=1)

# planted anomalies the agent should find later
rows.append((date(2026, 10, 14), "UPI/Croma Electronics/884213", -45000, "debit", "shopping"))
dup = (date(2026, 8, 9), "UPI/Swiggy/551122", -349.00, "debit", "food")
rows.append(dup)
rows.append(dup)  # duplicate charge

rows.sort(key=lambda r: r[0])

# CSV the agent sees (no category column, it must figure that out)
with open(Path("data/statement.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["date", "description", "amount", "type"])
    for r in rows:
        w.writerow([r[0].isoformat(), r[1], r[2], r[3]])

# answer key for the eval suite
monthly = defaultdict(lambda: defaultdict(float))
for r in rows:
    if r[3] == "debit":
        monthly[r[0].strftime("%Y-%m")][r[4]] += -r[2]

truth = {
    "monthly_spend_by_category": {m: {c: round(v, 2) for c, v in cats.items()}
                                  for m, cats in monthly.items()},
    "subscriptions": [s[0] for s in SUBS],
    "anomalies": ["UPI/Croma Electronics/884213 on 2026-10-14 (45000)",
                  "Duplicate UPI/Swiggy/551122 on 2026-08-09 (349.00 x2)"],
}
Path("data/truth.json").write_text(json.dumps(truth, indent=2))
print(f"Wrote {len(rows)} transactions")
