"""Regression checks for the hand-off from extraction to calculation and .ics.

Runs with pytest or python -m unittest discover -s tests -p test_verification.py.
Only the text-PDF checks require pdfplumber. All examples are fictional.
"""
import json
import threading
import unittest
from datetime import date
from http.client import HTTPConnection
from pathlib import Path

from deadline_engine import DeadlineEngine, Repository, init_db
from deadline_engine.ocr import extract_fields, pdf_text_available
from deadline_engine.web import BadRequest, create_server, parse_case

SAMPLES = Path(__file__).resolve().parents[1] / "docs" / "ornek-belgeler"
BASE = {"document_type": "GENERAL_PAYMENT_ORDER", "notification_method": "STANDARD",
        "event_date": "2026-12-01", "today": "2026-12-02", "user_confirmed": True}


def fields(data):
    """Send just the confirmed structured fields. Never send source text back."""
    return {**BASE, "document_type": data["document_type"]["value"],
            "notification_method": data["notification_method"]["value"],
            "event_date": data["event_date"]["value"] if data["event_date"] else None,
            "document_period_days": data["document_period_days"],
            "extraction_issue": data["extraction_issue"]}


class Verification(unittest.TestCase):
    def setUp(self):
        db = init_db()
        self.addCleanup(db.close)
        self.repo = Repository(db)
        self.engine = DeadlineEngine(self.repo)

    def calculate(self, text, **changes):
        data = extract_fields(text + "\nTebliğ tarihi: 01.12.2026").to_json()
        return self.engine.calculate(*parse_case({**fields(data), **changes}))

    def test_t104_explicit_form(self):
        for marker in ("Örnek No: 10", "ORNEK NO.10", "Örnek Numarası 10"):
            with self.subTest(marker=marker):
                r = self.calculate(f"ÖDEME EMRİ\n{marker}\nİtirazınızı 5 (beş) gün içinde iletin.")
                self.assertEqual((r.rule.code, r.last_day), ("SG-SÜR-09", date(2026, 12, 7)))

    def test_t105_payment_is_not_objection(self):
        r = self.calculate("ÖDEME EMRİ\nÖrnek No:7\n10 gün içinde ödeyiniz, itirazınızı yedi gün içinde bildirin.")
        self.assertEqual((r.rule.code, r.last_day), ("SG-SÜR-02", date(2026, 12, 8)))
        self.assertIsNone(extract_fields("10 gün içinde ödeyiniz").document_period_days)
        for line in ("10 gün içinde ödeyiniz. İtiraz süresi 7 gündür.",
                     "İtiraz süresi 7 gün, ödeme süresi 10 gün.",
                     "10 gün içinde ödeyiniz ve 7 gün içinde itiraz ediniz."):
            self.assertEqual(extract_fields(line).document_period_days, 7, line)

    def test_t106_unsupported_wins(self):
        for heading in ("VERGİ DAİRESİ", "İDARE MAHKEMESİ", "İCRA HUKUK MAHKEMESİ"):
            self.assertIn("SG-UYR-06", self.calculate(heading + "\nÖDEME EMRİ").reasons)

    def test_t107_final_judgment(self):
        r = self.calculate("HUKUK MAHKEMESİ\nGEREKÇELİ KARAR\nBu karar kesindir.")
        self.assertIn("SG-UYR-06", r.reasons)
        self.assertIsNone(r.last_day)

    def test_t108_conflicting_form_numbers(self):
        for markers in ("Örnek No: 10\nÖrnek No: 7", "KAMBİYO\nÖrnek No: 7", "Örnek No: 100"):
            r = self.calculate("ÖDEME EMRİ\n" + markers)
            self.assertIn("CONFLICTING_EVIDENCE", r.reasons)
            self.assertIsNone(r.last_day)

    def test_t109_multiple_objection_periods(self):
        for text in ("İtiraz 5 gün içinde\nİtiraz 7 gün içinde", "İtiraz 5 (yedi) gün içinde",
                     "İtiraz süresi 5 gün veya 7 gün."):
            self.assertIn("CONFLICTING_EVIDENCE", self.calculate("ÖDEME EMRİ\n" + text).reasons)

    def test_t110_mismatch_cannot_produce_date(self):
        r = self.calculate("ÖDEME EMRİ\nİtiraz 5 gün içinde")
        self.assertIsNone(r.last_day)
        self.assertIn("PERIOD_MISMATCH", r.reasons)
        for label in ("İtiraz süresi 5 gündür.", "ITIRAZ SURESI: 5 GUN", "İtiraz 5 gün.", "İtiraz süresi:\n5 gün"):
            self.assertIn("PERIOD_MISMATCH", self.calculate("ÖDEME EMRİ\n" + label).reasons)

    def test_t111_weeks_normalised(self):
        r = self.calculate("ASLİYE HUKUK MAHKEMESİ\nGEREKÇELİ KARAR\niki hafta içinde istinaf")
        self.assertEqual(r.last_day, date(2026, 12, 15))
        self.assertEqual(extract_fields("iki hafta içinde istinaf").document_period_days, 14)

    def test_t112_unconfirmed(self):
        self.assertIsNone(self.calculate("ÖDEME EMRİ", user_confirmed=False).last_day)
        for value in ("false", "true", 1, 0, None):
            with self.assertRaises(BadRequest):
                parse_case({**BASE, "user_confirmed": value})

    def test_t113_invalid_metadata(self):
        for value in ("7", False, -1, 0, 7.0):
            with self.assertRaises(BadRequest):
                parse_case({**BASE, "document_period_days": value})
        with self.assertRaises(BadRequest):
            parse_case({**BASE, "extraction_issue": "other"})

    def test_t114_missing_date(self):
        data = extract_fields("ÖDEME EMRİ\nDüzenleme tarihi: 02.12.2026\nTeslim alan: Muhatap")
        self.assertIsNone(data.event_date)
        r = self.engine.calculate(*parse_case(fields(data.to_json())))
        self.assertIn("SG-UYR-01", r.reasons)
        self.assertIsNone(r.last_day)

    def test_t115_conflicting_date_not_certain(self):
        x = extract_fields("Tebliğ tarihi: 01.12.2026\nTebliğ tarihi: 02.12.2026")
        self.assertFalse(x.event_date.certain)

    def test_t116_fixed_demo(self):
        r = self.engine.calculate(*parse_case({**BASE, "event_date": "2026-12-25", "today": "2026-12-29"}))
        self.assertEqual(r.last_day, date(2027, 1, 4))

    def test_t117_calendar(self):
        # Official lists, https://vakithesaplama.diyanet.gov.tr/icerik.php?icerik=158 and 159.
        fixed = {"01-01", "04-23", "05-01", "05-19", "07-15", "08-30", "10-28", "10-29"}
        actual = self.repo.holidays()
        for y, spring, summer in ((2026, 19, 26), (2027, 8, 15)):
            expected = {date.fromisoformat(f"{y}-{d}") for d in fixed}
            expected.update(date(y, 3, i) for i in range(spring, spring+4))
            expected.update(date(y, 5, i) for i in range(summer, summer+5))
            self.assertEqual(expected, {d for d in actual if d.year == y})
            self.assertEqual({date(y, 3, spring), date(y, 5, summer), date(y, 10, 28)},
                             {d for d in expected if actual[d].half_day})

    def test_t118_no_reclassification_of_unsupported_upload(self):
        r = self.calculate("VERGİ DAİRESİ\nÖDEME EMRİ", document_type="GENERAL_PAYMENT_ORDER")
        self.assertIsNone(r.last_day)


class LocalAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server(port=0)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(3)

    def request(self, path, body=None):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        try:
            if isinstance(body, dict):
                body = json.dumps(body).encode()
            conn.request("GET" if body is None else "POST", "/api/" + path, body)
            response = conn.getresponse()
            return response.status, response.read()
        finally:
            conn.close()

    def test_t119_calendar_file(self):
        status, body = self.request("ics", BASE)
        self.assertEqual(status, 200)
        self.assertIn(b"20261208", body)
        for change in ({"document_period_days": 5}, {"extraction_issue": "OUT_OF_SCOPE"},
                       {"user_confirmed": False}, {"event_date": None}):
            self.assertEqual(self.request("ics", {**BASE, **change})[0], 409)

    def test_t120_boolean_validation(self):
        self.assertEqual(self.request("calculate", {**BASE, "user_confirmed": "false"})[0], 400)

    def test_t121_aid(self):
        status, body = self.request("legal-aid")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["phone"], "0 222 240 71 72")
        self.assertEqual(json.loads(body)["email"], "adliyardim@eskisehirbarosu.org.tr")

    def test_t122_require_consent(self):
        for body in (b"%PDF-1.7", b"%PDF-" + bytes(131072)):
            status, response = self.request("extract", body)
            self.assertEqual(status, 400)
            self.assertEqual(json.loads(response), {"error": "consent required"})

    @unittest.skipUnless(pdf_text_available(), "requires pdfplumber")
    def test_t123_text_pdfs(self):
        self.assertTrue(json.loads(self.request("ocr-status")[1])["pdf_text"])
        for n, expected, day in ((3, "SG-SÜR-02", "2026-12-14"), (6, "SG-SÜR-02", "2026-12-08"),
                                 (7, "SG-SÜR-09", "2026-12-07"), (8, "PERIOD_MISMATCH", None)):
            with self.subTest(sample=n):
                status, body = self.request("extract?consent=1", next(SAMPLES.glob(f"{n}-*.pdf")).read_bytes())
                self.assertEqual(status, 200)
                data = json.loads(body)
                self.assertEqual(data["text_source"], "pdf_text")
                status, body = self.request("calculate", fields(data))
                self.assertEqual(status, 200)
                result = json.loads(body)
                self.assertIn(expected, result["reasons"])
                self.assertEqual((result["last_day"] or {}).get("iso"), day)
