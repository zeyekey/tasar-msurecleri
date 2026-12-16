"""Tests for database constraints and triggers (report Sections 4.2.4-4.2.5, 5.2)."""

from __future__ import annotations

import sqlite3

import pytest


def test_t50_overlapping_rule_rejected(conn: sqlite3.Connection) -> None:
    """T-50: a second rule for the same type and period is rejected."""
    conn.execute("INSERT INTO rule_set (rule_set_id, version, status) VALUES (2, '2027.01-A', 'draft')")
    with pytest.raises(sqlite3.DatabaseError, match="overlapping"):
        conn.execute(
            """INSERT INTO deadline_rule (rule_set_id, code, document_type, action, period_value,
               period_unit, authority, judicial_recess_applies, legal_basis, valid_from)
               VALUES (2, 'X', 'GENERAL_PAYMENT_ORDER', 'x', 10, 'day', 'x', 0, 'x', '2027-01-01')"""
        )


def test_t51_new_version_after_closing_old(conn: sqlite3.Connection) -> None:
    """T-51: closing the old rule, then adding a new version, is allowed."""
    conn.execute("UPDATE deadline_rule SET valid_to = '2027-01-01' WHERE code = 'SG-SÜR-02'")
    conn.execute("INSERT INTO rule_set (rule_set_id, version, status) VALUES (2, '2027.01-A', 'published')")
    conn.execute(
        """INSERT INTO deadline_rule (rule_set_id, code, document_type, action, period_value,
           period_unit, authority, judicial_recess_applies, legal_basis, valid_from)
           VALUES (2, 'SG-SÜR-02', 'GENERAL_PAYMENT_ORDER', 'x', 10, 'day', 'x', 0, 'x', '2027-01-01')"""
    )
    count = conn.execute(
        "SELECT COUNT(*) FROM deadline_rule WHERE document_type = 'GENERAL_PAYMENT_ORDER'"
    ).fetchone()[0]
    assert count == 2


def test_t52_published_rule_immutable(conn: sqlite3.Connection) -> None:
    """T-52: changing the period of a published rule is rejected."""
    with pytest.raises(sqlite3.DatabaseError, match="immutable"):
        conn.execute("UPDATE deadline_rule SET period_value = 10 WHERE code = 'SG-SÜR-02'")


def test_t53_published_rule_not_deletable(conn: sqlite3.Connection) -> None:
    """T-53: deleting a published rule is rejected."""
    with pytest.raises(sqlite3.DatabaseError, match="cannot be deleted"):
        conn.execute("DELETE FROM deadline_rule WHERE code = 'SG-SÜR-02'")


def test_t54_missing_field_cannot_hold_value(conn: sqlite3.Connection) -> None:
    """T-54: a field marked 'missing' cannot carry a value (3.2.5)."""
    conn.execute("INSERT INTO session VALUES ('s1', '2026-12-16T10:00', '2026-12-16T10:30')")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO session_field (session_id, field_name, value, status) "
            "VALUES ('s1', 'event_date', '2026-12-07', 'missing')"
        )


def test_t55_session_delete_cascades(conn: sqlite3.Connection) -> None:
    """T-55: deleting a session removes its fields (FOG-07)."""
    conn.execute("INSERT INTO session VALUES ('s1', '2026-12-16T10:00', '2026-12-16T10:30')")
    conn.execute(
        "INSERT INTO session_field (session_id, field_name, value, status, confirmed) "
        "VALUES ('s1', 'event_date', '2026-12-07', 'user_corrected', 1)"
    )
    conn.execute("DELETE FROM session WHERE session_id = 's1'")
    assert conn.execute("SELECT COUNT(*) FROM session_field").fetchone()[0] == 0
