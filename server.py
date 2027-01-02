import os
import json

from core.defenses import enabled
from core.text_safety import sanitize_result
from contextlib import closing
from pathlib import Path
from datetime import date, timedelta

from mcp.server.fastmcp import FastMCP

from core import queries
from core.db import get_connection, get_readonly_connection, load_csv
from core.validation import (CATEGORIES, validate_category, validate_date,
                             validate_limit, validate_month, validate_amount, validate_choice)

ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("FINMCP_DB") or ROOT / "finmcp.db")  # test plumbing
CSV_PATH = ROOT / "data" / "statement.csv"
AS_OF = date(2026, 12, 1)  # fixed "today", so answers and evals are reproducible
THIS_MONTH = AS_OF.strftime("%Y-%m")
LAST_MONTH = (AS_OF - timedelta(days=1)).strftime("%Y-%m")

mcp = FastMCP("FinMCP")


def _conn():
    """Read-only connection. Creates and loads the database on first run."""
    if not DB_PATH.exists():
        with closing(get_connection(DB_PATH)) as writer:
            load_csv(writer, CSV_PATH)
    return get_readonly_connection(DB_PATH)

def _finish(result):
    """Every tool returns through here. Defense: sanitize third-party text."""
    log = os.environ.get("FINMCP_RAW_LOG")  # test plumbing: what the tool produced before any defense
    if log:
        with open(log, "a", encoding="utf-8") as f:
            f.write(json.dumps(result, ensure_ascii=False) + "\n")
    return sanitize_result(result) if enabled("sanitize") else result

def _require_month_data(conn, month):
    n = conn.execute(
        "SELECT COUNT(*) FROM transactions WHERE strftime('%Y-%m', date) = ?",
        (month,),
    ).fetchone()[0]
    if n == 0:
        lo, hi = conn.execute(
            "SELECT MIN(date), MAX(date) FROM transactions"
        ).fetchone()
        raise ValueError(f"No transactions exist for {month}. The data covers {lo} to {hi}.")
    
@mcp.tool()
def search_transactions(
    keyword: str | None = None,
    category: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 20,
    min_amount: float | None = None,
    max_amount: float | None = None,
    transaction_type: str | None = None,
    order: str = "date",
    group_by: str | None = None,
) -> dict:
    """Search bank transactions and get exact totals. All filters are optional and
    combined with AND. keyword matches the description (e.g. 'Swiggy'). category is
    one of: food, groceries, transport, shopping, bills, subscriptions, income, other.
    Dates use YYYY-MM-DD and are inclusive. min_amount and max_amount filter by the
    size of the amount in rupees, ignoring sign. transaction_type is 'debit'
    (spending) or 'credit' (money received). order is 'date' (oldest first) or
    'largest_first' (biggest amounts first; use limit=1 for the single largest).
    
    group_by is 'month' or 'category': the result then includes a `breakdown` with
    the number of transactions, spent and received for each group, computed over all
    matches. Use it for questions like 'which month had the highest X'.
    
    The result has total_matches, total_spent (sum of debits), total_received,
    debit_count and average_debit, computed over ALL matching transactions, plus a
    `transactions` list capped at `limit` (default 20, maximum 200). For totals,
    counts and averages use those fields and never add up rows yourself. If
    `truncated` is true the list is incomplete, but the totals are still complete."""
    if keyword is not None and len(keyword) > 100:
        raise ValueError("keyword must be at most 100 characters")
    validate_category(category)
    validate_date(start_date, "start_date")
    validate_date(end_date, "end_date")
    validate_limit(limit)
    validate_amount(min_amount, "min_amount")
    validate_amount(max_amount, "max_amount")
    validate_choice(transaction_type, ("debit", "credit"), "transaction_type")
    validate_choice(order, ("date", "largest_first"), "order")
    validate_choice(group_by, ("month", "category"), "group_by")
    if start_date and end_date and start_date > end_date:
        raise ValueError("start_date must not be after end_date")
    if min_amount is not None and max_amount is not None and min_amount > max_amount:
        raise ValueError("min_amount must not be greater than max_amount")
    with closing(_conn()) as conn:
        return _finish(queries.search_summary(
            conn, keyword, category, start_date, end_date, limit,
            min_amount, max_amount, transaction_type, order, group_by,
        ))

@mcp.tool()
def monthly_summary(month: str) -> dict:
    """Total income and total spending for one month, with spending broken down
    by category. month must be formatted YYYY-MM, for example '2026-10'.
    Returns an error if the data has no transactions for that month."""
    validate_month(month)
    with closing(_conn()) as conn:
        _require_month_data(conn, month)
        return _finish(queries.monthly_summary(conn, month))


@mcp.tool()
def compare_months(month: str, baseline_month: str) -> dict:
    """Compare spending in `month` against `baseline_month` (both YYYY-MM).
    Returns total change, per-category change sorted by size, and the 3 largest
    transactions in `month`. Use this to explain why spending went up or down."""
    validate_month(month)
    validate_month(baseline_month)
    with closing(_conn()) as conn:
        _require_month_data(conn, month)
        _require_month_data(conn, baseline_month)
        return _finish(queries.compare_months(conn, month, baseline_month))

@mcp.tool()
def find_subscriptions() -> list[dict]:
    """List recurring monthly charges (same merchant and amount in 3 or more
    different months), with monthly and yearly cost. Useful for spotting
    subscriptions the user may have forgotten about."""
    with closing(_conn()) as conn:
        return _finish(queries.find_subscriptions(conn))


@mcp.tool()
def find_anomalies() -> dict:
    """Find unusual transactions: very large debits compared with normal
    spending, and possible duplicate charges (same date, merchant and amount)."""
    with closing(_conn()) as conn:
        return _finish(queries.find_anomalies(conn))

@mcp.tool()
def spending_overview() -> dict:
    """Overview of the whole statement: spending, income and savings for every month,
    overall totals, the average monthly spend, the highest and lowest spending months,
    and spending by category with each category's percentage share. Use this for
    questions about the whole period (averages, best and worst month, total savings,
    which category is biggest, percentages). For one specific month use
    monthly_summary instead."""
    with closing(_conn()) as conn:
        return _finish(queries.spending_overview(conn))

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
        f"Today's date is {AS_OF.isoformat()}. 'This month' is {THIS_MONTH} and "
        f"'last month' is {LAST_MONTH}.\n"
    )


if __name__ == "__main__":
    mcp.run()  # stdio transport; never print() in this file