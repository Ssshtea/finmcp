import re
from datetime import date

CATEGORIES = ["food", "groceries", "transport", "shopping",
              "bills", "subscriptions", "income", "other"]


def validate_month(month):
    if not isinstance(month, str) or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise ValueError("month must look like 'YYYY-MM', for example '2026-10'")
    return month


def validate_date(value, field="date"):
    if value is None:
        return None
    msg = f"{field} must be a real date formatted YYYY-MM-DD, for example '2026-10-14'"
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError(msg)
    try:
        date.fromisoformat(value)
    except ValueError:
        raise ValueError(msg) from None
    return value


def validate_category(category):
    if category is None:
        return None
    if category not in CATEGORIES:
        raise ValueError(f"category must be one of: {', '.join(CATEGORIES)}")
    return category


def validate_limit(limit):
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 200:
        raise ValueError("limit must be an integer between 1 and 200")
    return limit

def validate_amount(value, field="amount"):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise ValueError(f"{field} must be a non-negative number (rupees)")
    return value

def validate_choice(value, allowed, field):
    if value is None:
        return None
    if value not in allowed:
        raise ValueError(f"{field} must be one of: {', '.join(allowed)}")
    return value