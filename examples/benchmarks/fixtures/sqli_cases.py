"""Paired SQL injection fixtures (vulnerable, patched, and ambiguous)."""

from __future__ import annotations

import sqlite3
from typing import Any


def build_dynamic_query(username: str) -> str:
    return f"SELECT * FROM users WHERE username = '{username}'"


def fetch_user_fstring(conn: sqlite3.Connection, username: str) -> list[Any]:
    cur = conn.cursor()
    cur.execute(f"SELECT id, email FROM users WHERE username = '{username}'")
    return cur.fetchall()


def fetch_user_sqlalchemy_concat(session: Any, text: Any, order_code: str) -> Any:
    query = "SELECT * FROM orders WHERE code = '" + order_code + "'"
    return session.execute(text(query))


def fetch_user_parameterized(conn: sqlite3.Connection, username: str) -> list[Any]:
    cur = conn.cursor()
    cur.execute("SELECT id, email FROM users WHERE username = ?", (username,))
    return cur.fetchall()


def fetch_user_bindparams(session: Any, text: Any, order_code: str) -> Any:
    return session.execute(
        text("SELECT * FROM orders WHERE code = :code"),
        {"code": order_code},
    )


def fetch_user_dynamic_helper(conn: sqlite3.Connection, username: str) -> list[Any]:
    cur = conn.cursor()
    sql = build_dynamic_query(username)
    cur.execute(sql)
    return cur.fetchall()
