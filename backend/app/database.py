"""Runs checked queries as the read-only database user."""

import datetime as dt
import math
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from psycopg import sql
from psycopg_pool import ConnectionPool

from app.config import MAX_ROWS, READONLY_DATABASE_URL, STATEMENT_TIMEOUT_MS


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[list[Any]]
    truncated: bool


def create_pool() -> ConnectionPool:
    if not READONLY_DATABASE_URL:
        raise RuntimeError("READONLY_DATABASE_URL is empty. Set it in backend/.env")
    return ConnectionPool(
        READONLY_DATABASE_URL,
        min_size=0,  # keep nothing open while idle, so the database can sleep
        max_size=4,
        max_idle=120,
        timeout=30,
        check=ConnectionPool.check_connection,
        open=False,
    )


def run_query(pool: ConnectionPool, checked_sql: str, max_rows: int = MAX_ROWS) -> QueryResult:
    """Run SQL that has already passed check_sql()."""
    with pool.connection() as conn, conn.transaction(force_rollback=True):
        conn.execute("SET TRANSACTION READ ONLY")
        conn.execute(
            sql.SQL("SET LOCAL statement_timeout = {}").format(sql.Literal(STATEMENT_TIMEOUT_MS))
        )
        cursor = conn.execute(checked_sql)
        rows = cursor.fetchall()
        columns = [column.name for column in cursor.description]
    return QueryResult(
        columns=columns,
        rows=[[to_json(value) for value in row] for row in rows[:max_rows]],
        truncated=len(rows) > max_rows,
    )


def to_json(value: Any) -> Any:
    """Convert a PostgreSQL value into something JSON can hold."""
    if isinstance(value, Decimal):
        value = float(value)
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, dt.datetime) and value.time() == dt.time():
        return value.date().isoformat()
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return value.isoformat()
    if isinstance(value, (list, tuple)):
        return [to_json(item) for item in value]
    if isinstance(value, (bytes, memoryview)):
        return "(binary data)"
    return str(value)
