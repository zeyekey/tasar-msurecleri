"""Rule engine that turns confirmed document fields into a last day or a referral.

The checks follow the analysis report: work flow in Figure 9, rules SG-SÜR-01..09,
warnings SG-UYR-01..07 and functional requirements FG-06..FG-10, FG-16.
"""

from __future__ import annotations

from datetime import date, timedelta

from .calendar import apply_judicial_recess, roll_to_working_day
from .models import (
    METHOD_LABELS_TR,
    CaseInput,
    DeadlineResult,
    DocumentType,
    NotificationMethod,
    Status,
)
from .repository import Repository

ELECTRONIC_SERVICE_DAYS = 5   # SG-SÜR-07, TK m. 7/a
SUSPICIOUS_AGE_DAYS = 365     # FG-06: an event older than this must be re-confirmed
DEFAULT_MIN_DAYS_LEFT = 2     # SG-UYR-05 "çok az kalmış": team decision, see README


class DeadlineEngine:
    """Computes the last day for supported documents, or explains why it will not.

    The engine never guesses: whenever an input, a rule or the holiday calendar is
    missing or uncertain it returns ``NEEDS_INPUT``, ``NEW_IMAGE_REQUIRED`` or
    ``REFER`` without a date.
    """

    def __init__(self, repo: Repository, min_days_left: int = DEFAULT_MIN_DAYS_LEFT) -> None:
        """Create an engine.

        Args:
            repo: Database access object.
            min_days_left: If fewer whole days than this remain before the last day,
                no date is shown and the user is referred (SG-UYR-05).
        """
        self.repo = repo
        self.min_days_left = min_days_left

    # ------------------------------------------------------------------ public API
    def calculate(self, case: CaseInput, today: date) -> DeadlineResult:
        """Run all checks and, if they pass, compute the last day.

        Args:
            case: Fields extracted from the document and confirmed by the user.
            today: The current date. Passed in explicitly so that results are reproducible.

        Returns:
            A :class:`DeadlineResult`. ``last_day`` is set only when status is ``OK``.
        """
        early = self._pre_checks(case, today)
        if early is not None:
            return self._with_legal_aid(early)

        assert case.event_date is not None  # guaranteed by _pre_checks
        notification_date = self._notification_date(case)
        rule = self.repo.find_rule(case.document_type, notification_date)
        if rule is None:
            return self._with_legal_aid(DeadlineResult(
                Status.REFER, ["SG-SÜR-01", "NO_RULE"],
                "Bu belge için doğrulanmış bir süre kuralı bulunamadı. Son gün gösterilmiyor.",
            ))

        holidays = self.repo.holidays()
        adjustments: list[str] = []
        if case.notification_method is NotificationMethod.ELECTRONIC:
            adjustments.append(
                f"Elektronik adrese ulaşma {case.event_date:%d.%m.%Y}; tebliğ, izleyen 5. günün "
                f"sonunda ({notification_date:%d.%m.%Y}) yapılmış sayılır (SG-SÜR-07)."
            )
            if case.read_date is not None:
                adjustments.append("Okuma tarihi hesaba etki etmez (SG-SÜR-07).")

        # SG-SÜR-03: the day of service is not counted; holidays in between are counted.
        last_day = notification_date + timedelta(days=rule.period_days)

        if rule.judicial_recess_applies:
            recess = self.repo.judicial_recess(last_day)
            if recess is not None:
                extended = apply_judicial_recess(last_day, recess)
                if extended != last_day:
                    adjustments.append(
                        f"Süre adli tatilde ({last_day:%d.%m.%Y}) bittiği için "
                        f"{extended:%d.%m.%Y} tarihine uzadı ({recess.legal_basis}; SG-SÜR-06)."
                    )
                    last_day = extended

        rolled = roll_to_working_day(last_day, holidays)
        if rolled != last_day:
            adjustments.append(
                f"Son gün tatile ({last_day:%d.%m.%Y}) rastladığı için ilk iş gününe "
                f"({rolled:%d.%m.%Y}) uzadı (SG-SÜR-03)."
            )
            last_day = rolled

        reasons = ["SG-SÜR-01", rule.code, "SG-SÜR-03"]
        half_day = holidays.get(last_day)
        if half_day is not None and half_day.half_day:
            reasons.append("HALF_DAY_LAST_DAY")
            adjustments.append(
                f"Son gün yarım günlük tatile ({half_day.name}) denk geliyor; süre uzatılmadı. "
                "İşlemi öğleden önce yapmanız güvenlidir."
            )

        missing_years = self._uncovered_years(notification_date, last_day)
        if missing_years:
            return self._with_legal_aid(DeadlineResult(
                Status.REFER, ["SG-SÜR-01", "CALENDAR_NOT_COVERED"],
                "Hesap, tatil takvimi henüz doğrulanmamış bir yıla ("
                + ", ".join(str(y) for y in sorted(missing_years))
                + ") uzanıyor. Son gün gösterilmiyor.",
                notification_date=notification_date, rule=rule,
            ))

        days_left = (last_day - today).days
        if days_left < 0:
            return self._with_legal_aid(DeadlineResult(
                Status.REFER, ["SG-UYR-05", "EXPIRED"],
                "Girdiğiniz bilgilere göre süre geçmiş olabilir. Bir avukata veya Adli Yardım "
                "Bürosu'na hemen başvurun.",
                notification_date=notification_date, rule=rule,
            ))
        if days_left < self.min_days_left:
            return self._with_legal_aid(DeadlineResult(
                Status.REFER, ["SG-UYR-05", "TOO_LITTLE_TIME"],
                "Süre çok az kalmış olabilir. Bir avukata veya Adli Yardım Bürosu'na "
                "hemen başvurun.",
                notification_date=notification_date, rule=rule,
            ))

        method_label = METHOD_LABELS_TR[case.notification_method]
        warning = self.repo.warning_template("SG-UYR-03").format(
            notification_date=f"{notification_date:%d.%m.%Y}", method=method_label
        )
        reasons.append("SG-UYR-03")
        return self._with_legal_aid(DeadlineResult(
            status=Status.OK,
            reasons=reasons,
            # Python's str.lower() breaks the Turkish dotted İ, so the action is not lowercased.
            message=(
                f"Bu belge, şu işlem için {rule.period_value} "
                f"{'gün' if rule.period_unit == 'day' else 'hafta'} süre tanındığını "
                f"bildiriyor: {rule.action}. Başvuru yeri: {rule.authority}."
            ),
            notification_date=notification_date,
            last_day=last_day,
            days_left=days_left,
            rule=rule,
            adjustments=adjustments,
            office_deadline=f"{last_day:%d.%m.%Y} mesai bitimine kadar (dairede veya mahkemede)",
            electronic_deadline=f"{last_day:%d.%m.%Y} saat 23.59'a kadar (UYAP üzerinden)",
            warning=warning,
        ))

    # ------------------------------------------------------------------ helpers
    def _pre_checks(self, case: CaseInput, today: date) -> DeadlineResult | None:
        """Return an early result if the case cannot be calculated, else ``None``."""
        if case.unreadable_fields:
            return DeadlineResult(
                Status.NEW_IMAGE_REQUIRED, ["SG-UYR-07", "FG-03"],
                "Belgenin bazı alanları okunamadı ("
                + ", ".join(case.unreadable_fields)
                + "). Lütfen daha net bir fotoğraf çekin.",
            )
        if case.document_type is DocumentType.UNKNOWN:
            return DeadlineResult(
                Status.REFER, ["FG-16"],
                "Takip veya belge türü belirlenemedi. Son gün gösterilmiyor.",
            )
        if case.document_type is DocumentType.OUT_OF_SCOPE:
            return DeadlineResult(
                Status.REFER, ["SG-UYR-06"],
                "Bu belge türü için son gün hesaplanmıyor. Belgedeki süreyi bir avukatla "
                "veya Adli Yardım Bürosu ile teyit edin.",
            )
        if case.user_asks_strategy or case.irregular_notification_suspected:
            return DeadlineResult(
                Status.REFER, ["SG-UYR-05", "SG-UYR-04"],
                "Bu durum kişiye özgü hukuki değerlendirme gerektiriyor. Bir avukata veya "
                "Adli Yardım Bürosu'na başvurun.",
            )
        if case.notification_method is NotificationMethod.UNKNOWN:
            return DeadlineResult(
                Status.REFER, ["SG-UYR-05"],
                "Tebliğ şekli belirlenemedi. Son gün gösterilmiyor.",
            )
        if case.event_date is None:
            # SG-UYR-02: the issue date is never used as a fallback.
            reasons = ["SG-UYR-01"] + (["SG-UYR-02"] if case.issue_date else [])
            return DeadlineResult(
                Status.NEEDS_INPUT, reasons,
                "Belgede tebliğ ile ilgili tarih bulunamadı. Düzenleme tarihi süreyi "
                "başlatmaz. Tebliğ tarihini biliyorsanız girin.",
            )
        if case.event_date > today:
            return DeadlineResult(
                Status.NEEDS_INPUT, ["SG-UYR-01", "FG-06", "FUTURE_DATE"],
                "Girilen tarih bugünden sonra. Lütfen tarihi kontrol edin.",
            )
        if (today - case.event_date).days > SUSPICIOUS_AGE_DAYS and not case.year_reconfirmed:
            return DeadlineResult(
                Status.NEEDS_INPUT, ["FG-06", "SUSPICIOUS_YEAR"],
                "Tarihin yılı beklenenden eski görünüyor. Lütfen yılı yeniden doğrulayın.",
            )
        if not case.user_confirmed:
            return DeadlineResult(
                Status.NEEDS_INPUT, ["FG-07", "SG-UYR-01"],
                "Hesaptan önce işlem türünü, tebliğ şeklini ve tarihi onaylayın.",
            )
        return None

    @staticmethod
    def _notification_date(case: CaseInput) -> date:
        """Return the date of service that starts the period (SG-SÜR-07, -08)."""
        assert case.event_date is not None
        if case.notification_method is NotificationMethod.ELECTRONIC:
            return case.event_date + timedelta(days=ELECTRONIC_SERVICE_DAYS)
        return case.event_date  # STANDARD and DOOR_AFFIX use the event date itself

    def _uncovered_years(self, start: date, end: date) -> set[int]:
        """Years between ``start`` and ``end`` whose holiday list is not checked."""
        return set(range(start.year, end.year + 1)) - self.repo.covered_years()

    def _with_legal_aid(self, result: DeadlineResult) -> DeadlineResult:
        """Attach legal aid contact details to every result (FG-12)."""
        result.legal_aid = self.repo.legal_aid_office()
        return result

