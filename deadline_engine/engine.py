"""Rule engine that turns confirmed document fields into a last day or a referral.

The checks follow the analysis report: work flow in Figure 9, rules SG-SÜR-01..09,
warnings SG-UYR-01..07 and functional requirements FG-06..FG-10, FG-16.
"""

from __future__ import annotations

from datetime import date, timedelta

from .calendar import apply_judicial_recess, roll_to_working_day
from .checks import PreCheck, build_pre_check_chain
from .models import CaseInput, DeadlineResult, Status
from .notification import STRATEGIES
from .repository import Repository

DEFAULT_MIN_DAYS_LEFT = 2     # SG-UYR-05 "çok az kalmış": team decision, see README


class DeadlineEngine:
    """Computes the last day for supported documents, or explains why it will not.

    The engine never guesses: whenever an input, a rule or the holiday calendar is
    missing or uncertain it returns ``NEEDS_INPUT``, ``NEW_IMAGE_REQUIRED`` or
    ``REFER`` without a date.
    """

    def __init__(self, repo: Repository, min_days_left: int = DEFAULT_MIN_DAYS_LEFT,
                 pre_checks: PreCheck | None = None) -> None:
        """Create an engine.

        Args:
            repo: Database access object.
            min_days_left: If fewer whole days than this remain before the last day,
                no date is shown and the user is referred (SG-UYR-05).
            pre_checks: First link of the pre-check chain; defaults to the chain of
                Figure 9 (:func:`build_pre_check_chain`).
        """
        self.repo = repo
        self.min_days_left = min_days_left
        self.pre_checks = pre_checks or build_pre_check_chain()

    # ------------------------------------------------------------------ public API
    def calculate(self, case: CaseInput, today: date) -> DeadlineResult:
        """Run all checks and, if they pass, compute the last day.

        Args:
            case: Fields extracted from the document and confirmed by the user.
            today: The current date. Passed in explicitly so that results are reproducible.

        Returns:
            A :class:`DeadlineResult`. ``last_day`` is set only when status is ``OK``.
        """
        early = self.pre_checks.handle(case, today)
        if early is not None:
            return self._with_legal_aid(early)

        assert case.event_date is not None  # guaranteed by the pre-check chain
        strategy = STRATEGIES[case.notification_method]
        notification_date = strategy.service_date(case.event_date)
        rule = self.repo.find_rule(case.document_type, notification_date)
        if rule is None:
            return self._with_legal_aid(DeadlineResult(
                Status.REFER, ["SG-SÜR-01", "NO_RULE"],
                "Bu belge için doğrulanmış bir süre kuralı bulunamadı. Son gün gösterilmiyor.",
            ))

        holidays = self.repo.holidays()
        adjustments = strategy.notes(case.event_date, notification_date, case.read_date)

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

        warning = self.repo.warning_template("SG-UYR-03").format(
            notification_date=f"{notification_date:%d.%m.%Y}", method=strategy.label_tr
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
    def _uncovered_years(self, start: date, end: date) -> set[int]:
        """Years between ``start`` and ``end`` whose holiday list is not checked."""
        return set(range(start.year, end.year + 1)) - self.repo.covered_years()

    def _with_legal_aid(self, result: DeadlineResult) -> DeadlineResult:
        """Attach legal aid contact details to every result (FG-12)."""
        result.legal_aid = self.repo.legal_aid_office()
        return result

