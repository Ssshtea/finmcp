import statistics
def find_subscriptions(conn, min_months=3):
    """Recurring debits: same description and amount in at least min_months different months."""
    rows = conn.execute(
        "SELECT description, amount, "
        "COUNT(DISTINCT strftime('%Y-%m', date)) AS months, "
        "MIN(date) AS first_seen, MAX(date) AS last_seen "
        "FROM transactions WHERE type = 'debit' "
        "GROUP BY description, amount HAVING months >= ? "
        "ORDER BY description",
        (min_months,),
    ).fetchall()
    subs = []
    for r in rows:
        monthly = round(-r["amount"], 2)
        subs.append({
            "name": r["description"].removesuffix(" SUBSCRIPTION"),
            "description": r["description"],
            "monthly_cost": monthly,
            "yearly_cost": round(monthly * 12, 2),
            "months_seen": r["months"],
            "first_seen": r["first_seen"],
            "last_seen": r["last_seen"],
        })
    return subs


def find_anomalies(conn, z_threshold=3.0):
    """Unusually large debits (z-score) and possible duplicate charges."""
    debits = conn.execute(
        "SELECT id, date, description, amount FROM transactions WHERE type = 'debit'"
    ).fetchall()
    amounts = [-r["amount"] for r in debits]

    large = []
    if len(amounts) > 1:
        mean = statistics.mean(amounts)
        std = statistics.pstdev(amounts)
        if std > 0:
            for r in debits:
                z = (-r["amount"] - mean) / std
                if z >= z_threshold:
                    large.append({
                        "id": r["id"],
                        "date": r["date"],
                        "description": r["description"],
                        "amount": r["amount"],
                        "z_score": round(z, 1),
                    })

    dups = conn.execute(
        "SELECT date, description, amount, COUNT(*) AS times "
        "FROM transactions GROUP BY date, description, amount HAVING COUNT(*) > 1"
    ).fetchall()

    return {
        "large_transactions": large,
        "possible_duplicates": [dict(r) for r in dups],
    }

def search_transactions(conn, keyword=None, category=None,
                        start_date=None, end_date=None, limit=50,
                        min_amount=None, max_amount=None):
    sql = ("SELECT id, date, description, amount, type, category "
           "FROM transactions WHERE 1=1")
    params = []
    if keyword:
        sql += " AND description LIKE ?"
        params.append(f"%{keyword}%")
    if category:
        sql += " AND category = ?"
        params.append(category)
    if start_date:
        sql += " AND date >= ?"
        params.append(start_date)
    if end_date:
        sql += " AND date <= ?"
        params.append(end_date)
    if min_amount is not None:
        sql += " AND ABS(amount) >= ?"
        params.append(min_amount)
    if max_amount is not None:
        sql += " AND ABS(amount) <= ?"
        params.append(max_amount)
    sql += " ORDER BY date LIMIT ?"
    params.append(min(limit, 200))  # hard cap so one call can't dump everything
    return [dict(r) for r in conn.execute(sql, params)]

def monthly_summary(conn, month):
    """month is 'YYYY-MM'."""
    rows = conn.execute(
        "SELECT category, ROUND(SUM(-amount), 2) AS total "
        "FROM transactions "
        "WHERE type = 'debit' AND strftime('%Y-%m', date) = ? "
        "GROUP BY category",
        (month,),
    ).fetchall()
    by_category = {r["category"]: r["total"] for r in rows}
    income = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM transactions "
        "WHERE type = 'credit' AND strftime('%Y-%m', date) = ?",
        (month,),
    ).fetchone()[0]
    return {
        "month": month,
        "income": income,
        "total_spend": round(sum(by_category.values()), 2),
        "by_category": by_category,
    }

def compare_months(conn, month, baseline_month):
    cur = monthly_summary(conn, month)
    base = monthly_summary(conn, baseline_month)
    cats = set(cur["by_category"]) | set(base["by_category"])
    changes = []
    for c in cats:
        a = cur["by_category"].get(c, 0.0)
        b = base["by_category"].get(c, 0.0)
        changes.append({
            "category": c,
            "month_total": a,
            "baseline_total": b,
            "change": round(a - b, 2),
        })
    changes.sort(key=lambda x: abs(x["change"]), reverse=True)

    top = conn.execute(
        "SELECT date, description, amount, category FROM transactions "
        "WHERE type = 'debit' AND strftime('%Y-%m', date) = ? "
        "ORDER BY amount ASC LIMIT 3",
        (month,),
    ).fetchall()

    return {
        "month": month,
        "baseline_month": baseline_month,
        "total_spend": cur["total_spend"],
        "baseline_total_spend": base["total_spend"],
        "total_change": round(cur["total_spend"] - base["total_spend"], 2),
        "changes_by_category": changes,
        "largest_transactions_in_month": [dict(r) for r in top],
    }