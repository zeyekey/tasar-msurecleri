"""T-124 to T-130: rules confirmed by the lawyer's written answer and SG-UYR-06 exclusions.

Expected dates were worked out by hand on the 2026 calendar. All cases are fictional.
"""
import unittest
from datetime import date

from deadline_engine import (CaseInput, DeadlineEngine, DocumentType, NotificationMethod, Repository,
                             Status, init_db)
from deadline_engine.ics import build_ics

GEN = DocumentType.GENERAL_PAYMENT_ORDER
BILL = DocumentType.BILL_PAYMENT_ORDER
CIVIL = DocumentType.CIVIL_JUDGMENT


class ExpertRules(unittest.TestCase):
    """Run the real seed data in an in-memory database."""

    def setUp(self) -> None:
        self.conn = init_db(":memory:")
        self.addCleanup(self.conn.close)
        self.engine = DeadlineEngine(Repository(self.conn))

    def calc(self, doc: DocumentType, event: date, today: date, **extra: bool):
        """Calculate a confirmed case that was delivered by hand."""
        case = CaseInput(doc, NotificationMethod.STANDARD, event, True, **extra)
        return self.engine.calculate(case, today=today)

    def test_t124_half_day_october(self) -> None:
        """Wed 21.10.2026 + 7 = Wed 28.10.2026: not extended, offices close at 13.00."""
        r = self.calc(GEN, date(2026, 10, 21), date(2026, 10, 22))
        self.assertEqual(r.last_day, date(2026, 10, 28))
        self.assertIn("saat 13.00'e kadar", r.office_deadline)
        self.assertNotIn("mesai bitimine", r.office_deadline)
        self.assertIn("23.59", r.electronic_deadline)

    def test_t125_half_day_eve(self) -> None:
        """Tue 19.05.2026 + 7 = Tue 26.05.2026 (Kurban eve): same 13.00 closing time."""
        r = self.calc(GEN, date(2026, 5, 19), date(2026, 5, 20))
        self.assertEqual(r.last_day, date(2026, 5, 26))
        self.assertIn("saat 13.00'e kadar", r.office_deadline)

    def test_t126_full_working_day_keeps_office_hours(self) -> None:
        """Mon 07.12.2026 + 7 = Mon 14.12.2026: an ordinary day, no 13.00 notice."""
        r = self.calc(GEN, date(2026, 12, 7), date(2026, 12, 8))
        self.assertIn("mesai bitimine", r.office_deadline)
        self.assertNotIn("13.00", r.office_deadline + " ".join(r.adjustments))

    def test_t127_saturday_moves_for_office_and_uyap(self) -> None:
        """Mon 07.12.2026 + 5 = Sat 12.12.2026 -> Mon 14.12.2026 for both channels."""
        r = self.calc(BILL, date(2026, 12, 7), date(2026, 12, 8))
        self.assertEqual(r.last_day, date(2026, 12, 14))
        self.assertTrue(r.office_deadline.startswith("14.12.2026"))
        self.assertTrue(r.electronic_deadline.startswith("14.12.2026"))

    def test_t128_excluded_civil_case_has_no_date(self) -> None:
        """SG-UYR-06: a final judgment or a case heard in the recess is referred."""
        r = self.calc(CIVIL, date(2026, 7, 13), date(2026, 7, 14), excluded_civil_case=True)
        self.assertIs(r.status, Status.REFER)
        self.assertIsNone(r.last_day)
        self.assertIn("SG-UYR-06", r.reasons)
        with self.assertRaises(ValueError):
            build_ics(r)

    def test_t129_recess_extension_names_its_exception(self) -> None:
        """Mon 13.07.2026 + 14 = 27.07 in the recess -> 07.09.2026, with the art. 103 note."""
        r = self.calc(CIVIL, date(2026, 7, 13), date(2026, 7, 14))
        self.assertEqual(r.last_day, date(2026, 9, 7))
        self.assertIn("HMK m. 103", " ".join(r.adjustments))

    def test_t130_appeal_notes_registration_and_fees(self) -> None:
        """Registration date and fees are shown for an appeal only (HMK art. 343, 344)."""
        r = self.calc(CIVIL, date(2026, 11, 2), date(2026, 11, 3))
        self.assertEqual(r.last_day, date(2026, 11, 16))
        self.assertIn("HMK m. 343, 344", " ".join(r.adjustments))
        other = self.calc(GEN, date(2026, 12, 7), date(2026, 12, 8))
        self.assertNotIn("HMK m. 343", " ".join(other.adjustments))


if __name__ == "__main__":
    unittest.main()
