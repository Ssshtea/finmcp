from contextlib import closing
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from core import queries
from core.db import get_connection, get_readonly_connection, load_csv
from core.validation import (CATEGORIES, validate_category, validate_date,
                             validate_limit, validate_month)

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "finmcp.db"
CSV_PATH = ROOT / "data" / "statement.csv"

mcp = FastMCP("FinMCP")


def _conn():
    """Read-only connection. Creates and loads the database on first run."""
    if not DB_PATH.exists():
        with closing(get_connection(DB_PATH)) as writer:
            load_csv(writer, CSV_PATH)
    return get_readonly_connection(DB_PATH)


@mcp.tool()
def search_transactions(
    keyword: str | None = None,
    category: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 20,
) -> list[dict]:
    """Search bank transactions. All filters are optional and combined with AND.
    keyword matches the description text (e.g. 'Swiggy'). category is one of:
    food, groceries, transport, shopping, bills, subscriptions, income, other.
    Dates use YYYY-MM-DD. Amounts are negative for debits and positive for credits.
    Returns at most `limit` rows (1 to 200), oldest first."""
    if keyword is not None and len(keyword) > 100:
        raise ValueError("keyword must be at most 100 characters")
    validate_category(category)
    validate_date(start_date, "start_date")
    validate_date(end_date, "end_date")
    validate_limit(limit)
    if start_date and end_date and start_date > end_date:
        raise ValueError("start_date must not be after end_date")
    with closing(_conn()) as conn:
        return queries.search_transactions(
            conn, keyword, category, start_date, end_date, limit
        )


@mcp.tool()
def monthly_summary(month: str) -> dict:
    """Total income and total spending for one month, with spending broken down
    by category. month must be formatted YYYY-MM, for example '2026-10'."""
    validate_month(month)
    with closing(_conn()) as conn:
        return queries.monthly_summary(conn, month)


@mcp.tool()
def compare_months(month: str, baseline_month: str) -> dict:
    """Compare spending in `month` against `baseline_month` (both YYYY-MM).
    Returns total change, per-category change sorted by size, and the 3 largest
    transactions in `month`. Use this to explain why spending went up or down."""
    validate_month(month)
    validate_month(baseline_month)
    with closing(_conn()) as conn:
        return queries.compare_months(conn, month, baseline_month)


@mcp.tool()
def find_subscriptions() -> list[dict]:
    """List recurring monthly charges (same merchant and amount in 3 or more
    different months), with monthly and yearly cost. Useful for spotting
    subscriptions the user may have forgotten about."""
    with closing(_conn()) as conn:
        return queries.find_subscriptions(conn)


@mcp.tool()
def find_anomalies() -> dict:
    """Find unusual transactions: very large debits compared with normal
    spending, and possible duplicate charges (same date, merchant and amount)."""
    with closing(_conn()) as conn:
        return queries.find_anomalies(conn)


@mcp.resource("finmcp://info")
def data_info() -> str:
    """Background about the dataset: date range, currency, categories, conventions."""
    with closing(_conn()) as conn:
        lo, hi, n = conn.execute(
            "SELECT MIN(date), MAX(date), COUNT(*) FROM transactions"
        ).fetchone()
    return (
        f"FinMCP dataset: {n} bank transactions from {lo} to {hi}. Currency: INR.\n"
        f"Categories: {', '.join(CATEGORIES)}.\n"
        "Debits have negative amounts and credits positive amounts.\n"
        "Months are written YYYY-MM and dates YYYY-MM-DD."
    )


if __name__ == "__main__":
    mcp.run()  # stdio transport; never print() in this file