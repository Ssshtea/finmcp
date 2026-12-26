import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRUTH = json.loads((ROOT / "data" / "truth.json").read_text())
SPEND = TRUTH["monthly_spend_by_category"]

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