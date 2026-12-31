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

def _filters(keyword=None, category=None, start_date=None, end_date=None,
             min_amount=None, max_amount=None, tx_type=None):
    where, params = ["1=1"], []
    if keyword:
        where.append("description LIKE ?")
        params.append(f"%{keyword}%")
    if category:
        where.append("category = ?")
        params.append(category)
    if start_date:
        where.append("date >= ?")
        params.append(start_date)
    if end_date:
        where.append("date <= ?")
        params.append(end_date)
    if min_amount is not None:
        where.append("ABS(amount) >= ?")
        params.append(min_amount)
    if max_amount is not None:
        where.append("ABS(amount) <= ?")
        params.append(max_amount)
    if tx_type:
        where.append("type = ?")
        params.append(tx_type)
    return " AND ".join(where), params


def search_transactions(conn, keyword=None, category=None, start_date=None,
                        end_date=None, limit=50, min_amount=None, max_amount=None,
                        tx_type=None, order="date"):
    where, params = _filters(keyword, category, start_date, end_date,
                             min_amount, max_amount, tx_type)
    order_sql = "ABS(amount) DESC, date" if order == "largest_first" else "date, id"
    sql = ("SELECT id, date, description, amount, type, category FROM transactions "
           f"WHERE {where} ORDER BY {order_sql} LIMIT ?")
    return [dict(r) for r in conn.execute(sql, params + [min(limit, 200)])]


GROUPS = {"month": "strftime('%Y-%m', date)", "category": "category"}


def search_summary(conn, keyword=None, category=None, start_date=None,
                   end_date=None, limit=20, min_amount=None, max_amount=None,
                   tx_type=None, order="date", group_by=None):
    """Rows (capped at limit) plus exact totals computed over ALL matching rows."""
    where, params = _filters(keyword, category, start_date, end_date,
                             min_amount, max_amount, tx_type)
    agg = conn.execute(
        "SELECT COUNT(*) AS n, "
        "COALESCE(SUM(CASE WHEN type = 'debit' THEN 1 ELSE 0 END), 0) AS debit_count, "
        "COALESCE(SUM(CASE WHEN type = 'debit' THEN -amount ELSE 0 END), 0) AS spent, "
        "COALESCE(SUM(CASE WHEN type = 'credit' THEN amount ELSE 0 END), 0) AS received "
        f"FROM transactions WHERE {where}",
        params,
    ).fetchone()
    rows = search_transactions(conn, keyword, category, start_date, end_date,
                               limit, min_amount, max_amount, tx_type, order)
    out = {
        "total_matches": agg["n"],
        "returned": len(rows),
        "truncated": agg["n"] > len(rows),
        "total_spent": round(agg["spent"], 2),
        "total_received": round(agg["received"], 2),
        "debit_count": agg["debit_count"],
        "average_debit": round(agg["spent"] / agg["debit_count"], 2)
        if agg["debit_count"] else None,
        "transactions": rows,
    }
    if group_by in GROUPS:  # whitelisted names; filter values stay bound parameters
        out["breakdown"] = [dict(r) for r in conn.execute(
            f"SELECT {GROUPS[group_by]} AS {group_by}, COUNT(*) AS transactions, "
            "ROUND(SUM(CASE WHEN type = 'debit' THEN -amount ELSE 0 END), 2) AS spent, "
            "ROUND(SUM(CASE WHEN type = 'credit' THEN amount ELSE 0 END), 2) AS received "
            f"FROM transactions WHERE {where} GROUP BY 1 ORDER BY 1",
            params,
        )]
    return out


def spending_overview(conn):
    """Whole-statement overview: per-month figures, totals, extremes, category shares."""
    months = conn.execute(
        "SELECT strftime('%Y-%m', date) AS month, "
        "ROUND(SUM(CASE WHEN type = 'debit' THEN -amount ELSE 0 END), 2) AS spent, "
        "ROUND(SUM(CASE WHEN type = 'credit' THEN amount ELSE 0 END), 2) AS income "
        "FROM transactions GROUP BY month ORDER BY month"
    ).fetchall()
    month_rows = [
        {"month": m["month"], "spent": m["spent"], "income": m["income"],
         "saved": round(m["income"] - m["spent"], 2)}
        for m in months
    ]
    if not month_rows:
        return {"months": []}

    total_spent = round(sum(m["spent"] for m in month_rows), 2)
    total_income = round(sum(m["income"] for m in month_rows), 2)
    cats = conn.execute(
        "SELECT category, ROUND(SUM(-amount), 2) AS total FROM transactions "
        "WHERE type = 'debit' GROUP BY category ORDER BY total DESC"
    ).fetchall()
    return {
        "months": month_rows,
        "total_spent": total_spent,
        "total_income": total_income,
        "total_saved": round(total_income - total_spent, 2),
        "average_monthly_spend": round(total_spent / len(month_rows), 2),
        "highest_spend_month": max(month_rows, key=lambda m: m["spent"]),
        "lowest_spend_month": min(month_rows, key=lambda m: m["spent"]),
        "by_category": [
            {"category": r["category"], "total": r["total"],
             "share_pct": round(r["total"] / total_spent * 100, 1) if total_spent else 0.0}
            for r in cats
        ],
    }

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