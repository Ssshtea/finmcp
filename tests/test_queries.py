import json
from pathlib import Path

import pytest

from core.db import get_connection, load_csv
from core.queries import monthly_summary, search_transactions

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