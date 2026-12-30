"""Build an .ics reminder for a confirmed last day (FG-11).

The file is generated for download only; nothing is stored on the server.
It contains no name, case number or document text.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone

from .models import DeadlineResult, Status


def _escape(text: str) -> str:
    """Escape text for an iCalendar TEXT value (RFC 5545, 3.3.11)."""
    return (
        text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    )


def _fold(line: str) -> str:
    """Fold a content line to at most 75 octets (RFC 5545, 3.1)."""
    out, current = [], ""
    for ch in line:
        if len((current + ch).encode("utf-8")) > 75:
            out.append(current)
            current = " " + ch
        else:
            current += ch
    out.append(current)
    return "\r\n".join(out)


def build_ics(result: DeadlineResult, now: datetime | None = None) -> str:
    """Return the text of an all-day event on the last day with two reminders.

    Args:
        result: A result with status ``OK``.
        now: Timestamp for ``DTSTAMP``; defaults to the current UTC time.

    Raises:
        ValueError: If the result has no confirmed last day.
    """
    if result.status is not Status.OK or result.last_day is None or result.rule is None:
        raise ValueError("a reminder can only be created for a confirmed last day")
    now = now or datetime.now(timezone.utc)
    day: date = result.last_day
    uid = f"{day:%Y%m%d}-{uuid.uuid4().hex}@hukuk-asistani.local"
    summary = f"Son gün: {result.rule.action}"
    description = f"{result.message}\n{result.warning or ''}"
    if "HALF_DAY_LAST_DAY" in result.reasons:
        # Keep the same half-day notice after the user leaves the app.
        # The summary is also used as the text of both display alarms.
        summary = "Yarım gün uyarısı · " + summary
        description += "\n" + "\n".join(result.adjustments)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//ESOGU Tasarim Surecleri Grup 1//Hukuk Asistani//TR",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{now.astimezone(timezone.utc):%Y%m%dT%H%M%SZ}",
        f"DTSTART;VALUE=DATE:{day:%Y%m%d}",
        f"DTEND;VALUE=DATE:{day + timedelta(days=1):%Y%m%d}",
        f"SUMMARY:{_escape(summary)}",
        f"DESCRIPTION:{_escape(description)}",
    ]
    for days_before in (3, 1):
        lines += [
            "BEGIN:VALARM",
            "ACTION:DISPLAY",
            f"DESCRIPTION:{_escape(summary)}",
            f"TRIGGER:-P{days_before}D",
            "END:VALARM",
        ]
    lines += ["END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"
