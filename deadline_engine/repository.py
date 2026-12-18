"""SQLite access to rules, holidays and texts. The engine reads only through this class."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

from .models import DocumentType, Holiday, JudicialRecess, LegalAidOffice, Rule

DB_DIR = Path(__file__).resolve().parent.parent / "db"


def init_db(path: str | Path = ":memory:", check_same_thread: bool = True) -> sqlite3.Connection:
    """Create a database from ``db/schema_sqlite.sql`` and ``db/seed.sql``.

    Args:
        path: File path, or ``":memory:"`` for a throwaway database (used by tests
            and by the web demo).
        check_same_thread: Passed to :func:`sqlite3.connect`; the web server sets it
            to False and guards the shared in-memory connection with a lock.

    Returns:
        An open connection with foreign keys enabled.
    """
    conn = sqlite3.connect(str(path), check_same_thread=check_same_thread)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript((DB_DIR / "schema_sqlite.sql").read_text(encoding="utf-8"))
        already_seeded = conn.execute("SELECT COUNT(*) FROM rule_set").fetchone()[0] > 0
        if not already_seeded:
            conn.executescript((DB_DIR / "seed.sql").read_text(encoding="utf-8"))
        conn.commit()
    except BaseException:
        conn.close()
        raise
    return conn


class Repository:
    """Read-only queries used by :class:`deadline_engine.engine.DeadlineEngine`."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        """Wrap an open connection created by :func:`init_db` or ``sqlite3.connect``."""
        self.conn = conn

    def find_rule(self, document_type: DocumentType, on: date) -> Rule | None:
        """Return the published rule valid for ``document_type`` on date ``on``."""
        row = self.conn.execute(
            """
            SELECT r.code, r.document_type, r.action, r.period_value, r.period_unit,
                   r.authority, r.judicial_recess_applies, r.legal_basis, s.version
            FROM deadline_rule r JOIN rule_set s ON s.rule_set_id = r.rule_set_id
            WHERE s.status = 'published' AND r.document_type = ?
              AND r.valid_from <= ? AND (r.valid_to IS NULL OR r.valid_to > ?)
            """,
            (document_type.value, on.isoformat(), on.isoformat()),
        ).fetchone()
        if row is None:
            return None
        return Rule(
            code=row[0],
            document_type=DocumentType(row[1]),
            action=row[2],
            period_value=row[3],
            period_unit=row[4],
            authority=row[5],
            judicial_recess_applies=bool(row[6]),
            legal_basis=row[7],
            rule_set_version=row[8],
        )

    def holidays(self) -> dict[date, Holiday]:
        """Return all holidays keyed by date."""
        rows = self.conn.execute("SELECT holiday_date, name, half_day FROM holiday")
        return {
            date.fromisoformat(d): Holiday(date.fromisoformat(d), name, bool(half))
            for d, name, half in rows
        }

    def covered_years(self) -> set[int]:
        """Return the years whose holiday list has been checked."""
        return {y for (y,) in self.conn.execute("SELECT year FROM calendar_coverage")}

    def judicial_recess(self, on: date) -> JudicialRecess | None:
        """Return the judicial recess definition valid on ``on``."""
        row = self.conn.execute(
            """
            SELECT start_month_day, end_month_day, extension_days, legal_basis
            FROM judicial_recess
            WHERE valid_from <= ? AND (valid_to IS NULL OR valid_to > ?)
            """,
            (on.isoformat(), on.isoformat()),
        ).fetchone()
        return JudicialRecess(*row) if row else None

    def warning_template(self, code: str) -> str:
        """Return the template text of a warning (e.g. ``SG-UYR-03``)."""
        row = self.conn.execute(
            "SELECT template FROM warning_text WHERE code = ?", (code,)
        ).fetchone()
        if row is None:
            raise KeyError(f"warning text {code} is missing from the database")
        return row[0]

    def legal_aid_office(self) -> LegalAidOffice | None:
        """Return the legal aid office shown on result screens."""
        row = self.conn.execute(
            "SELECT name, city, location, phone, email, address, url FROM legal_aid_office ORDER BY office_id"
        ).fetchone()
        return LegalAidOffice(*row) if row else None
