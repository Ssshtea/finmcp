import json
import sqlite3
from pathlib import Path

import pytest

from core.db import get_connection, get_readonly_connection, load_csv
from core.queries import (compare_months, find_anomalies, find_subscriptions,
                          monthly_summary, search_transactions)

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