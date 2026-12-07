"""Shared parameterized SQLite query helpers."""

from __future__ import annotations

import sqlite3
from typing import Any


def build_where_clause(conditions: list[tuple[str, Any]]) -> tuple[str, list[Any]]:
    """Construct a parameterized WHERE clause from (sql_fragment, value) pairs."""
    clauses: list[str] = []
    params: list[Any] = []
    for sql_fragment, value in conditions:
        if value is not None:
            clauses.append(sql_fragment)
            if isinstance(value, (list, tuple)):
                params.extend(value)
            else:
                params.append(value)
    if not clauses:
        return "", params
    return " WHERE " + " AND ".join(clauses), params


def fetch_paginated(
    conn: sqlite3.Connection,
    *,
    select_sql: str,
    from_sql: str,
    conditions: list[tuple[str, Any]],
    order_by: str,
    limit: int,
    offset: int,
) -> tuple[int, list[sqlite3.Row]]:
    """Execute a parameterized COUNT(*) and paginated SELECT query."""
    where_sql, params = build_where_clause(conditions)
    total = int(
        conn.execute(f"SELECT COUNT(*) FROM {from_sql}{where_sql}", params).fetchone()[0]
    )
    rows = conn.execute(
        f"SELECT {select_sql} FROM {from_sql}{where_sql} ORDER BY {order_by} LIMIT ? OFFSET ?",
        [*params, limit, offset],
    ).fetchall()
    return total, rows
