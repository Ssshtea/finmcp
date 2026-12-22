import re
from contextlib import closing
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from core import queries
from core.db import get_connection, load_csv

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "finmcp.db"
CSV_PATH = ROOT / "data" / "statement.csv"

mcp = FastMCP("FinMCP")


def _conn():
    first_run = not DB_PATH.exists()
    conn = get_connection(DB_PATH)
    if first_run:
        load_csv(conn, CSV_PATH)
    return conn


def _check_month(month: str):
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise ValueError("month must look like 'YYYY-MM', for example '2026-10'")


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
    Returns at most `limit` rows (maximum 200), oldest first."""
    with closing(_conn()) as conn:
        return queries.search_transactions(
            conn, keyword, category, start_date, end_date, limit
        )


@mcp.tool()
def monthly_summary(month: str) -> dict:
    """Total income and total spending for one month, with spending broken down
    by category. month must be formatted YYYY-MM, for example '2026-10'."""
    _check_month(month)
    with closing(_conn()) as conn:
        return queries.monthly_summary(conn, month)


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


if __name__ == "__main__":
    mcp.run()  # stdio transport; never print() in this file