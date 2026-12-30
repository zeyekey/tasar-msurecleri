"""Data types shared by the repository, the calendar and the rule engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum


class DocumentType(StrEnum):
    """Document types recognised from the title, form and period expression (FG-16)."""

    GENERAL_PAYMENT_ORDER = "GENERAL_PAYMENT_ORDER"  # genel haciz yoluyla ilamsız takip
    BILL_PAYMENT_ORDER = "BILL_PAYMENT_ORDER"        # kambiyo senetlerine mahsus takip
    CIVIL_JUDGMENT = "CIVIL_JUDGMENT"                # hukuk mahkemesi kararı
    OUT_OF_SCOPE = "OUT_OF_SCOPE"                    # SG-UYR-06 list
    UNKNOWN = "UNKNOWN"                              # type could not be determined


class NotificationMethod(StrEnum):
    """How the document was served; decides which event starts the period."""

    STANDARD = "STANDARD"        # delivered in person; delivery date is the event
    ELECTRONIC = "ELECTRONIC"    # e-Tebligat; event = arrival at the e-address (SG-SÜR-07)
    DOOR_AFFIX = "DOOR_AFFIX"    # TK m. 21/1; event = date the notice was affixed (SG-SÜR-08)
    UNKNOWN = "UNKNOWN"


class Status(StrEnum):
    """Outcome of a calculation request."""

    OK = "OK"                                  # last day computed (state DF-02)
    NEEDS_INPUT = "NEEDS_INPUT"                # date missing/invalid/unconfirmed (state DF-01)
    NEW_IMAGE_REQUIRED = "NEW_IMAGE_REQUIRED"  # SG-UYR-07
    REFER = "REFER"                            # no date; refer to lawyer / legal aid


@dataclass(frozen=True)
class CaseInput:
    """Fields extracted from the document and confirmed by the user.

    Attributes:
        document_type: Detected document type.
        notification_method: How the document was served.
        event_date: Date of the event that starts the period for the given method
            (delivery date, arrival at the e-address, or affixing date). ``None`` if missing.
        user_confirmed: The user confirmed type, method and date (FG-07).
        issue_date: Date the document was drawn up. Never used as the start of a period
            (SG-UYR-02); only compared with ``event_date`` to catch mixed-up dates.
        read_date: e-Tebligat read date; informational only (SG-SÜR-07).
        year_reconfirmed: The user re-confirmed a date whose year looked suspicious (FG-06).
        same_day_confirmed: The user confirmed that the document was served on the day it
            was issued (SG-UYR-02).
        unreadable_fields: Names of fields OCR could not read (SG-UYR-07).
        irregular_notification_suspected: Possible irregular service (SG-UYR-05).
        user_asks_strategy: The user asks what to do rather than what the document says.
        excluded_civil_case: The judgment is final, or the case is also heard during the
            judicial recess (HMK art. 103). Neither is calculated (SG-UYR-06).
    """

    document_type: DocumentType
    notification_method: NotificationMethod
    event_date: date | None
    user_confirmed: bool
    issue_date: date | None = None
    read_date: date | None = None
    year_reconfirmed: bool = False
    unreadable_fields: tuple[str, ...] = ()
    irregular_notification_suspected: bool = False
    user_asks_strategy: bool = False
    excluded_civil_case: bool = False
    # Optional evidence from the upload. No text or image is needed for calculation.
    document_period_days: int | None = None
    extraction_issue: str | None = None
    same_day_confirmed: bool = False


@dataclass(frozen=True)
class Rule:
    """A published deadline rule loaded from the database."""

    code: str
    document_type: DocumentType
    action: str
    period_value: int
    period_unit: str
    authority: str
    judicial_recess_applies: bool
    legal_basis: str
    rule_set_version: str

    @property
    def period_days(self) -> int:
        """Length of the period in calendar days."""
        return self.period_value * (7 if self.period_unit == "week" else 1)


@dataclass(frozen=True)
class Holiday:
    """An official holiday; ``half_day`` marks arife-type afternoons."""

    day: date
    name: str
    half_day: bool


@dataclass(frozen=True)
class JudicialRecess:
    """Judicial recess definition (month-day strings, inclusive end)."""

    start_month_day: str
    end_month_day: str
    extension_days: int
    legal_basis: str


@dataclass(frozen=True)
class LegalAidOffice:
    """Contact details shown on every result screen (FG-12)."""

    name: str
    city: str
    location: str | None
    phone: str | None
    email: str | None
    address: str | None
    url: str | None


@dataclass
class DeadlineResult:
    """Result returned to the interface.

    ``last_day`` is set only when ``status`` is ``OK``. ``reasons`` lists the rule and
    warning codes that drove the outcome, so every result can be traced (FOG-06).
    """

    status: Status
    reasons: list[str] = field(default_factory=list)
    message: str = ""
    notification_date: date | None = None
    last_day: date | None = None
    days_left: int | None = None
    rule: Rule | None = None
    adjustments: list[str] = field(default_factory=list)
    office_deadline: str | None = None
    electronic_deadline: str | None = None
    warning: str | None = None
    urgent_notice: str | None = None  # set when very few days are left (SG-UYR-05)
    legal_aid: LegalAidOffice | None = None
