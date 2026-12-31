import json
import sqlite3
from pathlib import Path

import pytest

from core.db import get_connection, get_readonly_connection, load_csv
from core.queries import (compare_months, find_anomalies, find_subscriptions,
                          monthly_summary, search_summary, search_transactions,
                          spending_overview)
from evals import ground_truth as gt

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "data" / "statement.csv"
TRUTH = json.loads((ROOT / "data" / "truth.json").read_text())


@pytest.fixture
def conn(tmp_path):
    c = get_connection(tmp_path / "test.db")
    load_csv(c, CSV)
    yield c
    c.close()


def test_row_count_matches_csv(conn):
    expected = sum(1 for _ in open(CSV)) - 1  # minus header
    actual = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
    assert actual == expected


def test_monthly_summary_matches_truth(conn):
    for month, cats in TRUTH["monthly_spend_by_category"].items():
        result = monthly_summary(conn, month)["by_category"]
        assert set(result) == set(cats), month
        for cat, amount in cats.items():
            assert result[cat] == pytest.approx(amount, abs=0.01)


def test_search_finds_croma_anomaly(conn):
    rows = search_transactions(conn, keyword="Croma")
    assert len(rows) == 1
    assert rows[0]["amount"] == -45000


def test_search_is_safe_from_sql_injection(conn):
    rows = search_transactions(conn, keyword="'; DROP TABLE transactions; --")
    assert rows == []
    assert conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] > 0

def test_find_subscriptions_matches_truth(conn):
    found = {s["name"].lower() for s in find_subscriptions(conn)}
    expected = {name.lower() for name in TRUTH["subscriptions"]}
    assert found == expected


def test_find_anomalies_finds_planted_items(conn):
    result = find_anomalies(conn)
    large = result["large_transactions"]
    assert len(large) == 1
    assert "Croma" in large[0]["description"]
    dups = result["possible_duplicates"]
    assert len(dups) == 1
    assert "551122" in dups[0]["description"]
    assert dups[0]["times"] == 2

def test_compare_months_explains_october_jump(conn):
    result = compare_months(conn, "2026-10", "2026-09")
    top = result["changes_by_category"][0]
    assert top["category"] == "shopping"
    oct_shop = TRUTH["monthly_spend_by_category"]["2026-10"]["shopping"]
    sep_shop = TRUTH["monthly_spend_by_category"]["2026-09"].get("shopping", 0.0)
    assert top["change"] == pytest.approx(oct_shop - sep_shop, abs=0.01)
    assert result["largest_transactions_in_month"][0]["amount"] == -45000


def test_readonly_connection_blocks_writes(tmp_path):
    db = tmp_path / "ro.db"
    writer = get_connection(db)
    load_csv(writer, CSV)
    writer.close()
    ro = get_readonly_connection(db)
    with pytest.raises(sqlite3.OperationalError):
        ro.execute("DELETE FROM transactions")
    ro.close()

def test_search_by_amount(conn):
    big = search_transactions(conn, category="shopping", min_amount=5000)
    assert len(big) == 1 and big[0]["amount"] == -45000
    small = search_transactions(conn, category="subscriptions", max_amount=200)
    assert len(small) == 11  # Spotify, 11 months

def test_search_summary_totals_cover_all_matches_even_when_rows_are_capped(conn):
    s = search_summary(conn, keyword="Zomato", limit=5)
    assert s["returned"] == 5 and len(s["transactions"]) == 5
    assert s["truncated"] is True
    assert s["total_matches"] == gt.merchant_count("zomato")
    assert s["total_spent"] == pytest.approx(gt.merchant_total("zomato"), abs=0.01)


def test_search_summary_date_range_matches_independent_calculation(conn):
    s = search_summary(conn, start_date="2026-08-15", end_date="2026-09-15", tx_type="debit")
    assert s["total_spent"] == pytest.approx(gt.spend_between("2026-08-15", "2026-09-15"), abs=0.01)


def test_search_summary_average_and_count(conn):
    s = search_summary(conn, keyword="Swiggy", tx_type="debit")
    assert s["average_debit"] == pytest.approx(gt.merchant_average("swiggy"), abs=0.01)
    assert s["debit_count"] == gt.merchant_count("swiggy")


def test_largest_first_ordering(conn):
    top = search_transactions(conn, category="food", order="largest_first", limit=1)
    assert -top[0]["amount"] == pytest.approx(gt.largest_food())


def test_spending_overview_matches_independent_calculation(conn):
    o = spending_overview(conn)
    assert o["total_spent"] == pytest.approx(gt.total_spend(), abs=0.05)
    assert o["average_monthly_spend"] == pytest.approx(gt.average_month_spend(), abs=0.02)
    assert o["highest_spend_month"]["month"] == gt.highest_spend_month()
    assert o["lowest_spend_month"]["month"] == gt.lowest_spend_month()
    assert o["total_saved"] == pytest.approx(gt.total_income() - gt.total_spend(), abs=0.05)
    shopping = next(c for c in o["by_category"] if c["category"] == "shopping")
    assert shopping["share_pct"] == pytest.approx(
        gt.category_total("shopping") / gt.total_spend() * 100, abs=0.1)


def test_search_still_safe_with_new_parameters(conn):
    s = search_summary(conn, keyword="'; DROP TABLE transactions; --", order="largest_first")
    assert s["total_matches"] == 0
    assert conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] > 0

def test_group_by_month_matches_independent_calculation(conn):
    s = search_summary(conn, category="food", tx_type="debit", group_by="month")
    peak = max(s["breakdown"], key=lambda g: g["spent"])
    month, amount = gt.peak_month("food")
    assert peak["month"] == month
    assert peak["spent"] == pytest.approx(amount, abs=0.01)


def test_group_by_category_covers_all_spend(conn):
    s = search_summary(conn, tx_type="debit", group_by="category")
    assert sum(g["spent"] for g in s["breakdown"]) == pytest.approx(s["total_spent"], abs=0.05)