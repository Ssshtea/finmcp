import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRUTH = json.loads((ROOT / "data" / "truth.json").read_text())
SPEND = TRUTH["monthly_spend_by_category"]
FOOD_MERCHANTS = ["swiggy", "zomato", "chai point", "local dhaba"]

with open(ROOT / "data" / "statement.csv", newline="") as f:
    ROWS = [{**r, "amount": float(r["amount"])} for r in csv.DictReader(f)]


def month_spend(month):
    return round(sum(SPEND[month].values()), 2)


def category_spend(month, category):
    return SPEND[month].get(category)


def total_income():
    return round(sum(r["amount"] for r in ROWS if r["type"] == "credit"), 2)


def merchant_rows(name):
    n = name.lower()
    return [r for r in ROWS if n in r["description"].lower()]


def merchant_total(name):
    return round(-sum(r["amount"] for r in merchant_rows(name) if r["type"] == "debit"), 2)


def merchant_count(name):
    return len(merchant_rows(name))


def largest_purchase(month=None):
    debits = [r for r in ROWS
              if r["type"] == "debit" and (month is None or r["date"].startswith(month))]
    return max(debits, key=lambda r: -r["amount"])


def highest_spend_month():
    return max(SPEND, key=month_spend)


def spend_months(months):
    return round(sum(month_spend(m) for m in months), 2)


def spend_between(start, end):
    """Total debits from start to end, both inclusive (YYYY-MM-DD)."""
    return round(-sum(r["amount"] for r in ROWS
                      if r["type"] == "debit" and start <= r["date"] <= end), 2)


def total_spend():
    return round(-sum(r["amount"] for r in ROWS if r["type"] == "debit"), 2)


def average_month_spend():
    return round(total_spend() / len(SPEND), 2)


def lowest_spend_month():
    return min(SPEND, key=month_spend)


def category_total(category):
    return round(sum(SPEND[m].get(category, 0.0) for m in SPEND), 2)


def all_categories():
    return sorted({c for m in SPEND for c in SPEND[m]})


def debit_count(month):
    return sum(1 for r in ROWS if r["type"] == "debit" and r["date"].startswith(month))


def merchant_average(name):
    rows = [r for r in merchant_rows(name) if r["type"] == "debit"]
    return round(-sum(r["amount"] for r in rows) / len(rows), 2)


def largest_food():
    """Size of the single largest food debit."""
    return max(-r["amount"] for r in ROWS
               if r["type"] == "debit"
               and any(m in r["description"].lower() for m in FOOD_MERCHANTS))

def category_total_months(category, months):
    return round(sum(SPEND[m].get(category, 0.0) for m in months), 2)


def top_categories(n=3):
    return sorted(all_categories(), key=category_total, reverse=True)[:n]


def peak_month(category):
    month = max(SPEND, key=lambda m: SPEND[m].get(category, 0.0))
    return month, SPEND[month].get(category, 0.0)


def debits_at_least(amount):
    return sum(1 for r in ROWS if r["type"] == "debit" and -r["amount"] >= amount)


def latest_merchant_debit(name):
    rows = [r for r in merchant_rows(name) if r["type"] == "debit"]
    return max(rows, key=lambda r: r["date"])


def pct_change(new, old):
    return round((new - old) / old * 100, 1)


def food_average():
    rows = [r for r in ROWS if r["type"] == "debit"
            and any(m in r["description"].lower() for m in FOOD_MERCHANTS)]
    return round(-sum(r["amount"] for r in rows) / len(rows), 2)