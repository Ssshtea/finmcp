def search_transactions(conn, keyword=None, category=None,
                        start_date=None, end_date=None, limit=50):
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