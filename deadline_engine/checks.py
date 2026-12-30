"""Pre-checks that stop a calculation before any date is produced (Chain of Responsibility).

Each check either returns an early :class:`DeadlineResult` or passes the case to the next
check. The order follows the decision steps of Figure 9 in the analysis report: an
unreadable image is reported before scope questions, and scope questions before missing
or unconfirmed dates.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

from .models import CaseInput, DeadlineResult, DocumentType, NotificationMethod, Status

SUSPICIOUS_AGE_DAYS = 365     # FG-06: an event older than this must be re-confirmed


class PreCheck(ABC):
    """One link of the chain."""

    def __init__(self) -> None:
        self._next: PreCheck | None = None

    def then(self, nxt: PreCheck) -> PreCheck:
        """Link ``nxt`` after this check and return it, so links can be chained."""
        self._next = nxt
        return nxt

    def handle(self, case: CaseInput, today: date) -> DeadlineResult | None:
        """Return an early result, or ``None`` if every check in the chain passed."""
        result = self.check(case, today)
        if result is not None or self._next is None:
            return result
        return self._next.handle(case, today)

    @abstractmethod
    def check(self, case: CaseInput, today: date) -> DeadlineResult | None:
        """Return an early result if this check fails, else ``None``."""


class UnreadableFieldsCheck(PreCheck):
    """SG-UYR-07, FG-03: a field could not be read, so ask for a new image."""

    def check(self, case: CaseInput, today: date) -> DeadlineResult | None:
        if not case.unreadable_fields:
            return None
        return DeadlineResult(
            Status.NEW_IMAGE_REQUIRED, ["SG-UYR-07", "FG-03"],
            "Belgenin bazı alanları okunamadı ("
            + ", ".join(case.unreadable_fields)
            + "). Lütfen daha net bir fotoğraf çekin.",
        )


class DocumentTypeCheck(PreCheck):
    """FG-16 and SG-UYR-06: the type is unknown or out of scope."""

    def check(self, case: CaseInput, today: date) -> DeadlineResult | None:
        if case.extraction_issue == "CONFLICTING_EVIDENCE":
            return DeadlineResult(
                Status.REFER, ["FG-16", "CONFLICTING_EVIDENCE"],
                "Belgedeki başlık, form numarası veya süre bilgileri çelişiyor. "
                "Son gün hesaplanmadı. Belgeyi bir avukatla kontrol edin.",
            )
        if case.document_type is DocumentType.UNKNOWN:
            return DeadlineResult(
                Status.REFER, ["FG-16"],
                "Takip veya belge türü belirlenemedi. Son gün gösterilmiyor.",
            )
        if case.document_type is DocumentType.OUT_OF_SCOPE or case.extraction_issue == "OUT_OF_SCOPE":
            return DeadlineResult(
                Status.REFER, ["SG-UYR-06"],
                "Bu belge türü için son gün hesaplanmıyor. Belgedeki süreyi bir avukatla "
                "veya Adli Yardım Bürosu ile teyit edin.",
            )
        if case.document_type is DocumentType.CIVIL_JUDGMENT and case.excluded_civil_case:
            return DeadlineResult(
                Status.REFER, ["SG-UYR-06", "EXCLUDED_CIVIL_CASE"],
                "Kesin kararlar ve adli tatilde de görülen işler için son gün hesaplanmıyor. "
                "Belgedeki süreyi bir avukatla veya Adli Yardım Bürosu ile teyit edin.",
            )
        return None


class PersonalAssessmentCheck(PreCheck):
    """SG-UYR-04, -05: strategy question or suspected irregular service."""

    def check(self, case: CaseInput, today: date) -> DeadlineResult | None:
        if not (case.user_asks_strategy or case.irregular_notification_suspected):
            return None
        return DeadlineResult(
            Status.REFER, ["SG-UYR-05", "SG-UYR-04"],
            "Bu durum kişiye özgü hukuki değerlendirme gerektiriyor. Bir avukata veya "
            "Adli Yardım Bürosu'na başvurun.",
        )


class NotificationMethodCheck(PreCheck):
    """SG-UYR-05: the method of service is unknown."""

    def check(self, case: CaseInput, today: date) -> DeadlineResult | None:
        if case.notification_method is not NotificationMethod.UNKNOWN:
            return None
        return DeadlineResult(
            Status.REFER, ["SG-UYR-05"],
            "Tebliğ şekli belirlenemedi. Son gün gösterilmiyor.",
        )


class EventDatePresentCheck(PreCheck):
    """SG-UYR-01, -02: the starting date is missing; the issue date is never used."""

    def check(self, case: CaseInput, today: date) -> DeadlineResult | None:
        if case.event_date is not None:
            return None
        reasons = ["SG-UYR-01"] + (["SG-UYR-02"] if case.issue_date else [])
        return DeadlineResult(
            Status.NEEDS_INPUT, reasons,
            "Tebliğ tarihi eksik olduğu için son gün hesaplanamıyor. Düzenleme tarihi "
            "süreyi başlatmaz. Tebliğ tarihini biliyorsanız girin.",
        )


class FutureDateCheck(PreCheck):
    """FG-06: the date lies after today."""

    def check(self, case: CaseInput, today: date) -> DeadlineResult | None:
        assert case.event_date is not None
        if case.event_date <= today:
            return None
        return DeadlineResult(
            Status.NEEDS_INPUT, ["SG-UYR-01", "FG-06", "FUTURE_DATE"],
            "Girilen tarih bugünden sonra. Lütfen tarihi kontrol edin.",
        )


class SuspiciousYearCheck(PreCheck):
    """FG-06: an old date must be re-confirmed (OCR read 2026 as 2076 in B02)."""

    def check(self, case: CaseInput, today: date) -> DeadlineResult | None:
        assert case.event_date is not None
        if (today - case.event_date).days <= SUSPICIOUS_AGE_DAYS or case.year_reconfirmed:
            return None
        return DeadlineResult(
            Status.NEEDS_INPUT, ["FG-06", "SUSPICIOUS_YEAR"],
            "Tarihin yılı beklenenden eski görünüyor. Lütfen yılı yeniden doğrulayın.",
        )


class IssueDateConflictCheck(PreCheck):
    """SG-UYR-02, FG-06: the service date looks like the issue date or precedes it.

    A document cannot be served before it is drawn up, so that case never gets a date.
    Service on the same day is possible but rare, so the user must confirm it.
    """

    def check(self, case: CaseInput, today: date) -> DeadlineResult | None:
        assert case.event_date is not None
        if case.issue_date is None or case.event_date > case.issue_date:
            return None
        if case.event_date < case.issue_date:
            return DeadlineResult(
                Status.NEEDS_INPUT, ["SG-UYR-02", "FG-06", "EVENT_BEFORE_ISSUE"],
                "Girdiğiniz tebliğ tarihi, belgenin düzenleme tarihinden önce. Belge "
                "yazılmadan size ulaşmış olamaz. Lütfen iki tarihi de kontrol edin.",
            )
        if case.same_day_confirmed:
            return None
        return DeadlineResult(
            Status.NEEDS_INPUT, ["SG-UYR-02", "SAME_AS_ISSUE_DATE"],
            "Tebliğ tarihi ile düzenleme tarihi aynı gün girildi. Düzenleme tarihi süreyi "
            "başlatmaz. Belge size gerçekten o gün mü ulaştı? Emin değilseniz bilgileri "
            "düzeltin ve “Bu tarihi bilmiyorum” seçeneğini işaretleyin.",
        )


class ConfirmationCheck(PreCheck):
    """FG-07: type, method and date must be confirmed by the user."""

    def check(self, case: CaseInput, today: date) -> DeadlineResult | None:
        if case.user_confirmed:
            return None
        return DeadlineResult(
            Status.NEEDS_INPUT, ["FG-07", "SG-UYR-01"],
            "Hesaptan önce işlem türünü, tebliğ şeklini ve tarihi onaylayın.",
        )


def build_pre_check_chain() -> PreCheck:
    """Return the first link of the chain in the order of Figure 9."""
    head = UnreadableFieldsCheck()
    (head.then(DocumentTypeCheck())
         .then(PersonalAssessmentCheck())
         .then(NotificationMethodCheck())
         .then(EventDatePresentCheck())
         .then(FutureDateCheck())
         .then(SuspiciousYearCheck())
         .then(IssueDateConflictCheck())
         .then(ConfirmationCheck()))
    return head
