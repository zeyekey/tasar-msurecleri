"""Unit tests for the rule engine.

Every expected date below was worked out by hand on a calendar before the code
was run. Test IDs (T-xx) are the ones used in the report's test tables
(docs/test-cases.md). All documents and dates are fictional.
"""

from __future__ import annotations

from datetime import date

import pytest

from deadline_engine import CaseInput, DeadlineEngine, DocumentType, NotificationMethod, Status

GEN = DocumentType.GENERAL_PAYMENT_ORDER
BILL = DocumentType.BILL_PAYMENT_ORDER
CIVIL = DocumentType.CIVIL_JUDGMENT
STD = NotificationMethod.STANDARD
ELEC = NotificationMethod.ELECTRONIC
DOOR = NotificationMethod.DOOR_AFFIX


def case(doc: DocumentType, method: NotificationMethod, event: date | None, **kw: object) -> CaseInput:
    """Build a confirmed case unless ``user_confirmed`` is overridden."""
    kw.setdefault("user_confirmed", True)
    return CaseInput(document_type=doc, notification_method=method, event_date=event, **kw)  # type: ignore[arg-type]


# --------------------------------------------------------------------------- dates
@pytest.mark.parametrize(
    ("tid", "doc", "method", "event", "today", "expected", "why"),
    [
        # T-01 SG-SÜR-02: served Mon 07.12.2026, day of service not counted, +7 = Mon 14.12.
        ("T-01", GEN, STD, date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 14), "basic 7 days"),
        # T-02 SG-SÜR-09: kambiyo, Mon 07.12 + 5 = Sat 12.12 -> Mon 14.12.
        ("T-02", BILL, STD, date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 14), "5 days, weekend roll"),
        # T-03 Sun 27.12.2026 + 5 = Fri 01.01.2027 (New Year) -> Sat, Sun -> Mon 04.01.2027.
        ("T-03", BILL, DOOR, date(2026, 12, 27), date(2026, 12, 28), date(2027, 1, 4), "holiday + weekend roll across years"),
        # T-04 Mon 26.10 + 7 = Mon 02.11; 28.10 (half) and 29.10 inside the period are counted.
        ("T-04", GEN, STD, date(2026, 10, 26), date(2026, 10, 27), date(2026, 11, 2), "holidays inside period counted"),
        # T-05 SG-SÜR-07: arrives Tue 01.12; served at end of 5th day Sun 06.12; +7 = Sun 13.12 -> Mon 14.12.
        ("T-05", GEN, ELEC, date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 14), "e-Tebligat 5th day"),
        # T-06 SG-SÜR-08: affixed Thu 03.12 (muhtar pickup on 04.12 is irrelevant) + 7 = Thu 10.12.
        ("T-06", GEN, DOOR, date(2026, 12, 3), date(2026, 12, 4), date(2026, 12, 10), "door affixing date"),
        # T-07 SG-SÜR-06: served Mon 13.07 + 14 = Mon 27.07 (in recess) -> 31.08 + 7 = Mon 07.09.
        ("T-07", CIVIL, STD, date(2026, 7, 13), date(2026, 7, 14), date(2026, 9, 7), "judicial recess extension"),
        # T-08 SG-SÜR-04: same timing for an enforcement case is NOT extended: Mon 20.07 + 7 = Mon 27.07.
        ("T-08", GEN, STD, date(2026, 7, 20), date(2026, 7, 21), date(2026, 7, 27), "no recess for enforcement"),
        # T-09 recess boundary: Mon 17.08 + 14 = Mon 31.08 (last recess day) -> Mon 07.09.
        ("T-09", CIVIL, STD, date(2026, 8, 17), date(2026, 8, 18), date(2026, 9, 7), "ends on last recess day"),
        # T-10 just after recess: Tue 25.08 + 14 = Tue 08.09, outside recess, unchanged.
        ("T-10", CIVIL, STD, date(2026, 8, 25), date(2026, 8, 26), date(2026, 9, 8), "ends after recess"),
        # T-11 Wed 20.05 + 7 = Wed 27.05 (Kurban 1) -> 28, 29, 30 holiday, 31 Sun -> Mon 01.06.
        ("T-11", GEN, STD, date(2026, 5, 20), date(2026, 5, 21), date(2026, 6, 1), "multi-day religious holiday"),
        # T-12 half day: Tue 19.05 + 7 = Tue 26.05 (Kurban arife, half day) -> not extended.
        ("T-12", GEN, STD, date(2026, 5, 19), date(2026, 5, 20), date(2026, 5, 26), "half-day not extended"),
    ],
)
def test_last_day(engine: DeadlineEngine, tid: str, doc: DocumentType, method: NotificationMethod,
                  event: date, today: date, expected: date, why: str) -> None:
    """The computed last day equals the hand-computed date."""
    result = engine.calculate(case(doc, method, event), today=today)
    assert result.status is Status.OK, f"{tid} ({why}): {result.reasons} {result.message}"
    assert result.last_day == expected, f"{tid} ({why})"


def test_t05_read_date_has_no_effect(engine: DeadlineEngine) -> None:
    """T-05b: an early or late read date does not change the result (SG-SÜR-07)."""
    base = engine.calculate(case(GEN, ELEC, date(2026, 12, 1)), today=date(2026, 12, 2))
    read = engine.calculate(case(GEN, ELEC, date(2026, 12, 1), read_date=date(2026, 12, 2)),
                            today=date(2026, 12, 2))
    assert base.last_day == read.last_day == date(2026, 12, 14)
    assert read.notification_date == date(2026, 12, 6)


def test_t12_half_day_is_flagged(engine: DeadlineEngine) -> None:
    """T-12b: a last day on a half-day holiday is flagged for the user."""
    result = engine.calculate(case(GEN, STD, date(2026, 5, 19)), today=date(2026, 5, 20))
    assert "HALF_DAY_LAST_DAY" in result.reasons


def test_t13_result_contains_basis_and_warning(engine: DeadlineEngine) -> None:
    """T-13: every date carries its basis, both end times and the SG-UYR-03 text (FG-10)."""
    result = engine.calculate(case(GEN, DOOR, date(2026, 12, 3)), today=date(2026, 12, 4))
    assert result.rule is not None and result.rule.code == "SG-SÜR-02"
    assert result.rule.rule_set_version == "2026.12-A"
    assert "03.12.2026" in (result.warning or "")
    assert "kapıya yapıştırma" in (result.warning or "")
    assert "mesai bitimine" in (result.office_deadline or "")
    assert "23.59" in (result.electronic_deadline or "")
    assert result.legal_aid is not None
    assert result.days_left == 6


def test_t14_message_has_no_directive_language(engine: DeadlineEngine) -> None:
    """T-14: the explanation describes the document, it does not instruct (SG-UYR-04)."""
    result = engine.calculate(case(GEN, STD, date(2026, 12, 7)), today=date(2026, 12, 8))
    text = result.message.lower()
    for banned in ("etmelisiniz", "haklısınız", "usulsüz", "zamanaşımı"):
        assert banned not in text
    assert "bildiriyor" in text


# --------------------------------------------------------------------------- refusals
def test_t20_missing_date_needs_input(engine: DeadlineEngine) -> None:
    """T-20: no event date -> no last day (SG-UYR-01, FG-08)."""
    result = engine.calculate(case(GEN, STD, None), today=date(2026, 12, 16))
    assert result.status is Status.NEEDS_INPUT
    assert result.last_day is None
    assert "SG-UYR-01" in result.reasons


def test_t21_issue_date_never_used(engine: DeadlineEngine) -> None:
    """T-21: an issue date alone never starts the period (SG-UYR-02)."""
    result = engine.calculate(case(GEN, STD, None, issue_date=date(2026, 12, 2)),
                              today=date(2026, 12, 16))
    assert result.status is Status.NEEDS_INPUT
    assert result.last_day is None
    assert "SG-UYR-02" in result.reasons


def test_t22_unconfirmed_needs_input(engine: DeadlineEngine) -> None:
    """T-22: without user confirmation nothing is calculated (FG-07)."""
    result = engine.calculate(case(GEN, STD, date(2026, 12, 7), user_confirmed=False),
                              today=date(2026, 12, 8))
    assert result.status is Status.NEEDS_INPUT
    assert result.last_day is None


def test_t23_future_date_rejected(engine: DeadlineEngine) -> None:
    """T-23: a date after today fails validation (FG-06)."""
    result = engine.calculate(case(GEN, STD, date(2026, 12, 20)), today=date(2026, 12, 16))
    assert result.status is Status.NEEDS_INPUT
    assert "FUTURE_DATE" in result.reasons


def test_t24_suspicious_year_needs_reconfirmation(engine: DeadlineEngine) -> None:
    """T-24: a date more than a year old must be re-confirmed (FG-06, OCR year errors)."""
    old = case(GEN, STD, date(2025, 12, 7))
    assert engine.calculate(old, today=date(2026, 12, 16)).status is Status.NEEDS_INPUT
    reconfirmed = case(GEN, STD, date(2025, 12, 7), year_reconfirmed=True)
    # Re-confirmed, the date passes validation, but no published rule covers 2025 -> refer.
    result = engine.calculate(reconfirmed, today=date(2026, 12, 16))
    assert "SUSPICIOUS_YEAR" not in result.reasons
    assert result.status is Status.REFER
    assert result.last_day is None


def test_t25_unknown_type_refers(engine: DeadlineEngine) -> None:
    """T-25: unknown document type -> no date (FG-16)."""
    result = engine.calculate(case(DocumentType.UNKNOWN, STD, date(2026, 12, 7)),
                              today=date(2026, 12, 8))
    assert result.status is Status.REFER
    assert result.last_day is None


def test_t26_out_of_scope_refers(engine: DeadlineEngine) -> None:
    """T-26: out-of-scope documents are explained but get no date (SG-UYR-06)."""
    result = engine.calculate(case(DocumentType.OUT_OF_SCOPE, STD, date(2026, 12, 7)),
                              today=date(2026, 12, 8))
    assert result.status is Status.REFER
    assert "SG-UYR-06" in result.reasons
    assert result.legal_aid is not None


def test_t27_unknown_method_refers(engine: DeadlineEngine) -> None:
    """T-27: unclear method of service -> refer (SG-UYR-05)."""
    result = engine.calculate(case(GEN, NotificationMethod.UNKNOWN, date(2026, 12, 7)),
                              today=date(2026, 12, 8))
    assert result.status is Status.REFER


@pytest.mark.parametrize("flag", ["irregular_notification_suspected", "user_asks_strategy"])
def test_t28_personal_assessment_refers(engine: DeadlineEngine, flag: str) -> None:
    """T-28: suspected irregular service or a strategy question -> refer (SG-UYR-05)."""
    result = engine.calculate(case(GEN, STD, date(2026, 12, 7), **{flag: True}),
                              today=date(2026, 12, 8))
    assert result.status is Status.REFER
    assert result.last_day is None


def test_t29_unreadable_asks_new_image(engine: DeadlineEngine) -> None:
    """T-29: unreadable fields -> new photo, no date (SG-UYR-07, FG-03)."""
    result = engine.calculate(case(GEN, STD, date(2026, 12, 7), unreadable_fields=("event_date",)),
                              today=date(2026, 12, 8))
    assert result.status is Status.NEW_IMAGE_REQUIRED


def test_t30_expired_refers(engine: DeadlineEngine) -> None:
    """T-30: Tue 01.12 + 7 = Tue 08.12 < 16.12 -> expired, no date (SG-UYR-05)."""
    result = engine.calculate(case(GEN, STD, date(2026, 12, 1)), today=date(2026, 12, 16))
    assert result.status is Status.REFER
    assert "EXPIRED" in result.reasons
    assert result.last_day is None


@pytest.mark.parametrize(("today", "days_left", "notice"), [
    (date(2026, 12, 16), 0, "Son gün bugün."),
    (date(2026, 12, 15), 1, "Son güne 1 gün kaldı."),
    (date(2026, 12, 14), 2, None),
])
def test_t31_too_little_time(engine: DeadlineEngine, today: date, days_left: int,
                             notice: str | None) -> None:
    """T-31: Wed 09.12 + 7 = Wed 16.12; fewer than 2 days -> date plus urgent notice (SG-UYR-05)."""
    result = engine.calculate(case(GEN, STD, date(2026, 12, 9)), today=today)
    assert result.status is Status.OK
    assert result.last_day == date(2026, 12, 16)
    assert result.days_left == days_left
    assert ("TOO_LITTLE_TIME" in result.reasons) is (notice is not None)
    if notice is None:
        assert result.urgent_notice is None
    else:
        assert result.urgent_notice.startswith(notice)
        assert "Adli Yardım Bürosu'na hemen başvurun" in result.urgent_notice
        assert result.legal_aid is not None


def test_t32_uncovered_calendar_year_refers(engine: DeadlineEngine) -> None:
    """T-32: Tue 28.12.2027 + 7 = 04.01.2028; 2028 holidays not checked -> refer (SG-SÜR-01)."""
    result = engine.calculate(case(GEN, STD, date(2027, 12, 28)), today=date(2027, 12, 29))
    assert result.status is Status.REFER
    assert "CALENDAR_NOT_COVERED" in result.reasons


# --------------------------------------------------------------------------- design patterns
@pytest.mark.parametrize(("kw", "status", "code"), [
    # Every check fails at once: the unreadable image is reported first (Figure 9).
    ({"document_type": DocumentType.UNKNOWN, "event_date": None, "user_confirmed": False,
      "unreadable_fields": ("title",)}, Status.NEW_IMAGE_REQUIRED, "SG-UYR-07"),
    # Without the image problem, the scope question comes before the missing date.
    ({"document_type": DocumentType.UNKNOWN, "event_date": None, "user_confirmed": False},
     Status.REFER, "FG-16"),
    # A missing date is reported before the missing confirmation.
    ({"event_date": None, "user_confirmed": False}, Status.NEEDS_INPUT, "SG-UYR-01"),
])
def test_t33_pre_check_chain_order(engine: DeadlineEngine, kw: dict[str, object],
                                   status: Status, code: str) -> None:
    """T-33: the first failing link of the pre-check chain decides the outcome."""
    fields: dict[str, object] = {"document_type": GEN, "notification_method": STD,
                                 "event_date": date(2026, 12, 7), "user_confirmed": True}
    fields.update(kw)
    result = engine.calculate(CaseInput(**fields), today=date(2026, 12, 8))  # type: ignore[arg-type]
    assert result.status is status
    assert result.reasons[0] == code


def test_t34_every_known_method_has_a_strategy() -> None:
    """T-34: each method of service maps to a strategy; only UNKNOWN has none (refer)."""
    from deadline_engine.notification import STRATEGIES

    assert set(STRATEGIES) == set(NotificationMethod) - {NotificationMethod.UNKNOWN}
    arrival = date(2026, 12, 1)
    assert STRATEGIES[STD].service_date(arrival) == arrival
    assert STRATEGIES[DOOR].service_date(arrival) == arrival
    assert STRATEGIES[ELEC].service_date(arrival) == date(2026, 12, 6)
