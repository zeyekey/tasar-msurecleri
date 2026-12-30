"""Repeatable HTTP checks using fictional inputs, never human or expert evidence.

Run from the project root:
    python -m unittest discover -s tests -p test_scenarios.py -v
"""
from http.client import HTTPConnection
import json
import threading
import unittest

from deadline_engine.web import create_server


class DemoScenarios(unittest.TestCase):
    """Observe server responses through an isolated loopback server and memory DB."""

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

    def post(self, path, fields, expected=200):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        try:
            data = {"user_confirmed": True, "document_type": "GENERAL_PAYMENT_ORDER",
                    "notification_method": "STANDARD", "today": "2026-12-08", **fields}
            conn.request("POST", "/api/" + path, json.dumps(data), {"Content-Type": "application/json"})
            res = conn.getresponse()
            payload = res.read()
            self.assertEqual(res.status, expected, payload[:160])
            if expected == 200 and path == "ics":
                self.assertEqual(res.headers.get_content_type(), "text/calendar")
                lines = payload.split(b"\r\n")
                self.assertLessEqual(max(map(len, lines)), 75)
                return payload.decode("utf-8").replace("\r\n ", "")
            return json.loads(payload)
        finally:
            conn.close()

    def test_s01_missing_service_date(self):
        """S01 | Belge B | Sadece düzenleme tarihi ile sonuç ve takvim üretilmemeli."""
        data = {"issue_date": "2026-12-02", "event_date": None}
        result = self.post("calculate", data)
        self.assertEqual(result["status"], "NEEDS_INPUT")
        self.assertIsNone(result["last_day"])
        self.assertIn("SG-UYR-02", result["reasons"])
        self.assertIn("error", self.post("ics", data, expected=409))

    def test_s02_electronic_arrival(self):
        """S02 | Belge C | 1 Aralık geliş, 3 Aralık okuma, 14 Aralık takvim ve iki alarm."""
        data = {"notification_method": "ELECTRONIC", "event_date": "2026-12-01",
                "read_date": "2026-12-03"}
        result = self.post("calculate", data)
        self.assertEqual(result["notification_date"]["iso"], "2026-12-06")
        self.assertEqual(result["last_day"]["iso"], "2026-12-14")
        self.assertIn("avukatla teyit", result["warning"])
        self.assertEqual(result["legal_aid"]["phone"], "0 222 240 71 72")
        event = self.post("ics", data)
        self.assertIn("DTSTART;VALUE=DATE:20261214", event)
        self.assertEqual(event.count("BEGIN:VALARM"), 2)
        self.assertIn("TRIGGER:-P3D", event)
        self.assertIn("TRIGGER:-P1D", event)
        self.assertNotIn("Yarım gün", event)

    def test_s03_appeal_text(self):
        """S03 | İstinaf | Dilekçenin verilebildiği iki yer ve inceleme mercii ayırt edilmeli."""
        data = {"document_type": "CIVIL_JUDGMENT", "event_date": "2026-12-01"}
        result = self.post("calculate", data)
        self.assertEqual(result["last_day"]["iso"], "2026-12-15")
        self.assertIn("343", result["rule"]["legal_basis"])
        reminder = self.post("ics", data)
        for phrase in ("Kararı veren mahkeme", "başka bir yer mahkemesine", "bölge adliye mahkemesi"):
            self.assertIn(phrase, result["rule"]["authority"])
            self.assertIn(phrase, result["message"])
            self.assertIn(phrase, reminder)

    def test_s04_same_day_different_rules(self):
        """S04 | Belge A | 7 Aralık girişinde iki tür aynı güne ulaşıyor, gerekçeleri farklı."""
        data = {"event_date": "2026-12-07"}
        general = self.post("calculate", data)
        bill = self.post("calculate", {**data, "document_type": "BILL_PAYMENT_ORDER"})
        self.assertEqual(general["last_day"]["iso"], "2026-12-14")
        self.assertEqual(bill["last_day"], general["last_day"])
        self.assertEqual(general["rule"]["authority"], "İcra dairesi")
        self.assertEqual(bill["rule"]["authority"], "İcra mahkemesi")
        self.assertIn("12.12.2026", " ".join(bill["adjustments"]))
        self.assertFalse(general["adjustments"])

    def test_s05_half_day_notice(self):
        """S05 | 28 Ekim | Saat 13.00 uyarısı hem sunucu yanıtında hem takvimde kalmalı."""
        data = {"event_date": "2026-10-21", "today": "2026-10-22"}
        result = self.post("calculate", data)
        self.assertEqual(result["last_day"]["iso"], "2026-10-28")
        self.assertIn("HALF_DAY_LAST_DAY", result["reasons"])
        self.assertIn("saat 13.00'e kadar", " ".join(result["adjustments"]))
        self.assertIn("saat 13.00'e kadar", result["office_deadline"])
        self.assertIn("23.59", result["electronic_deadline"])
        event = self.post("ics", data)
        self.assertIn("DTSTART;VALUE=DATE:20261028", event)
        self.assertIn("saat 13.00'e kadar", event.replace("\r\n ", ""))
        self.assertEqual(event.count("Yarım gün uyarısı"), 3)


if __name__ == "__main__":
    unittest.main()
