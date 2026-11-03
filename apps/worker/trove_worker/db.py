"""Database access for the worker (psycopg 3)."""

from __future__ import annotations

import os
from typing import Any, cast

import psycopg
from psycopg.rows import dict_row


def database_url() -> str | None:
    return os.environ.get("DATABASE_URL") or None


def connect() -> psycopg.Connection[dict[str, Any]]:
    """Open an autocommit connection with dict rows. The claim is a single statement (so it commits
    and releases its row lock at once); the persist step wraps its writes in `with conn.transaction()`.
    """
    url = database_url()
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    # psycopg's connect() stub returns Connection[TupleRow] even with row_factory=dict_row, so cast
    # to the dict-row type the row_factory actually produces at runtime.
    conn = psycopg.connect(url, row_factory=dict_row)  # pyright: ignore[reportArgumentType]
    conn.autocommit = True
    return cast("psycopg.Connection[dict[str, Any]]", conn)
