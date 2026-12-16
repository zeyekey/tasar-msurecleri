"""Shared fixtures: a fresh in-memory database per test."""

from __future__ import annotations

import sqlite3
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deadline_engine import DeadlineEngine, Repository, init_db  # noqa: E402


@pytest.fixture()
def conn() -> Iterator[sqlite3.Connection]:
    """A seeded in-memory SQLite database."""
    connection = init_db(":memory:")
    yield connection
    connection.close()


@pytest.fixture()
def engine(conn: sqlite3.Connection) -> DeadlineEngine:
    """An engine reading from the seeded database."""
    return DeadlineEngine(Repository(conn))
