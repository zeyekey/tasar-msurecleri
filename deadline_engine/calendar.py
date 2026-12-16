"""Working-day and judicial-recess helpers (SG-SÜR-03, SG-SÜR-06)."""

from __future__ import annotations

from datetime import date, timedelta

from .models import Holiday, JudicialRecess


def is_non_working_day(day: date, holidays: dict[date, Holiday]) -> bool:
    """Return True for Saturdays, Sundays and full-day official holidays.

    Half-day holidays (arife, 28 October) count as working days. This is the
    conservative choice (it never moves a deadline later) and is still open for
    expert confirmation; see README, "Open questions".
    """
    if day.weekday() >= 5:
        return True
    holiday = holidays.get(day)
    return holiday is not None and not holiday.half_day


def roll_to_working_day(day: date, holidays: dict[date, Holiday]) -> date:
    """Move ``day`` forward to the first working day (İİK m. 19, HMK m. 93)."""
    while is_non_working_day(day, holidays):
        day += timedelta(days=1)
    return day


def recess_bounds(year: int, recess: JudicialRecess) -> tuple[date, date]:
    """Return the first and last day of the judicial recess in ``year``."""
    sm, sd = (int(x) for x in recess.start_month_day.split("-"))
    em, ed = (int(x) for x in recess.end_month_day.split("-"))
    return date(year, sm, sd), date(year, em, ed)


def apply_judicial_recess(day: date, recess: JudicialRecess) -> date:
    """Extend a deadline ending inside the recess to ``extension_days`` after its end.

    HMK m. 104: a period ending in the recess is extended by one week counted
    from the day after the recess ends; with a 31 August end this is 7 September.
    """
    start, end = recess_bounds(day.year, recess)
    if start <= day <= end:
        return end + timedelta(days=recess.extension_days)
    return day
