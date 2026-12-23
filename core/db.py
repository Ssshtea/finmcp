import csv
import sqlite3

from core.categorize import categorize
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    description TEXT NOT NULL,
    amount REAL NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('debit', 'credit')),
    category TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tx_date ON transactions(date);
"""
def get_readonly_connection(db_path="finmcp.db"):
    """Connection that cannot modify the database. Used by the MCP server."""
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn

def get_connection(db_path="finmcp.db"):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def load_csv(conn, csv_path):
    conn.executescript(SCHEMA)
    conn.execute("DELETE FROM transactions")  # reloading never duplicates rows
    with open(csv_path, newline="") as f:
        rows = [
            (r["date"], r["description"], float(r["amount"]), r["type"],
             categorize(r["description"], r["type"]))
            for r in csv.DictReader(f)
        ]
    conn.executemany(
        "INSERT INTO transactions (date, description, amount, type, category) "
        "VALUES (?, ?, ?, ?, ?)",
        rows,
    )
    conn.commit()
    return len(rows)


if __name__ == "__main__":
    conn = get_connection()
    n = load_csv(conn, "data/statement.csv")
    print(f"Loaded {n} transactions into finmcp.db")