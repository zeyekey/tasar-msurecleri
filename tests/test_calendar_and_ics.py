"""Tests for calendar helpers and the .ics reminder."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from deadline_engine import CaseInput, DeadlineEngine, DocumentType, NotificationMethod
from deadline_engine.calendar import apply_judicial_recess, is_non_working_day
from deadline_engine.ics import build_ics
from deadline_engine.models import Holiday, JudicialRecess

RECESS = JudicialRecess("07-20", "08-31", 7, "HMK m. 102-104")


@pytest.mark.parametrize(("day", "expected"), [
    (date(2026, 12, 12), True),    # Saturday
    (date(2026, 12, 13), True),    # Sunday
    (date(2026, 12, 14), False),   # Monday
    (date(2026, 10, 29), True),    # Republic Day
    (date(2026, 10, 28), False),   # half day counts as working day
])
def test_t40_non_working_days(day: date, expected: bool) -> None:
    """T-40: weekends and full holidays are non-working; half days are working."""
    holidays = {
        date(2026, 10, 28): Holiday(date(2026, 10, 28), "arife", True),
        date(2026, 10, 29): Holiday(date(2026, 10, 29), "Cumhuriyet Bayramı", False),
    }
    assert is_non_working_day(day, holidays) is expected


@pytest.mark.parametrize(("day", "expected"), [
    (date(2026, 7, 19), date(2026, 7, 19)),   # day before recess
    (date(2026, 7, 20), date(2026, 9, 7)),    # first recess day
    (date(2026, 8, 31), date(2026, 9, 7)),    # last recess day
    (date(2026, 9, 1), date(2026, 9, 1)),     # after recess
])
def test_t41_recess_boundaries(day: date, expected: date) -> None:
    """T-41: recess extension applies on both boundary days and nowhere else."""
    assert apply_judicial_recess(day, RECESS) == expected


def test_t42_ics_reminder(engine: DeadlineEngine) -> None:
    """T-42: the .ics is an all-day event on the last day with 3- and 1-day alarms."""
    result = engine.calculate(
        CaseInput(DocumentType.GENERAL_PAYMENT_ORDER, NotificationMethod.STANDARD,
                  date(2026, 12, 7), user_confirmed=True),
        today=date(2026, 12, 8),
    )
    ics = build_ics(result, now=datetime(2026, 12, 8, 9, 0, tzinfo=timezone.utc))
    assert "DTSTART;VALUE=DATE:20261214" in ics
    assert "DTEND;VALUE=DATE:20261215" in ics
    assert ics.count("BEGIN:VALARM") == 2
    assert "TRIGGER:-P3D" in ics and "TRIGGER:-P1D" in ics
    assert all(len(line.encode("utf-8")) <= 75 for line in ics.split("\r\n"))


def test_t43_ics_refused_without_date(engine: DeadlineEngine) -> None:
    """T-43: no reminder can be produced when no date was shown (FG-08)."""
    result = engine.calculate(
        CaseInput(DocumentType.GENERAL_PAYMENT_ORDER, NotificationMethod.STANDARD, None,
                  user_confirmed=True),
        today=date(2026, 12, 8),
    )
    with pytest.raises(ValueError):
        build_ics(result)
