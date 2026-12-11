import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from time import monotonic
from sqlglot import exp, parse_one
from sqlglot.errors import ParseError

DB_PATH = Path(__file__).resolve().parents[3] / "data" / "enterprise_ops.db"
TABLES = {"customers", "products", "inventory", "orders"}
FUNCTIONS = {"abs", "avg", "coalesce", "count", "lower", "max", "min",
             "round", "sum", "total", "upper"}
MAX_ROWS = 100
MAX_QUERY_LENGTH = 4_000
QUERY_TIMEOUT_SECONDS = 2.0


def _authorize(
    action: int,
    name: str | None,
    detail: str | None,
    database: str | None,
    _source: str | None,
) -> int:
    """Allow SELECT, reads from the seeded tables, and selected functions."""
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and database in ("main", None) and name in TABLES:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and detail in FUNCTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def query_database(sql_query: str) -> str:
    """Run one read-only SQLite SELECT against the enterprise database.

    Tables and columns:
    - customers(id, name)
    - products(sku, name, unit_price_cents)
    - inventory(city, sku, quantity)
    - orders(id, customer_id, sku, quantity, total_cents)

    Prices and order totals are stored in cents.
    """
    query = sql_query.strip().removesuffix(";").rstrip()
    if (
        len(query) > MAX_QUERY_LENGTH
        or ";" in query
        or "\x00" in query
        or not re.match(r"SELECT\b", query, re.IGNORECASE)
    ):
        return json.dumps({"error": "Provide one SELECT statement."})
    try:
        statement = parse_one(query, read="sqlite")
    except ParseError:
        return json.dumps({"error": "Invalid SQL statement."})

    if not isinstance(statement, exp.Select):
        return json.dumps({"error": "Provide one SELECT statement."})

    try:
        with closing(
            sqlite3.connect(
                f"{DB_PATH.as_uri()}?mode=ro",
                uri=True,
                timeout=QUERY_TIMEOUT_SECONDS,
            )
        ) as connection:
            connection.set_authorizer(_authorize)
            deadline = monotonic() + QUERY_TIMEOUT_SECONDS
            connection.set_progress_handler(lambda: monotonic() >= deadline, 1_000)

            cursor = connection.execute(query)
            rows = cursor.fetchmany(MAX_ROWS + 1)
            return json.dumps({
                "columns": [column[0] for column in cursor.description],
                "rows": rows[:MAX_ROWS],
                "truncated": len(rows) > MAX_ROWS,
            })
    except sqlite3.Error:
        return json.dumps({"error": "Query failed or was rejected."})