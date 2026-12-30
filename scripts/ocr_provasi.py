"""Probe Turkish LSTM and the unmodified demo OCR flow on one fictional photo.

From the repository root: python scripts/ocr_provasi.py
Exit codes: 0 passed, 1 incorrect or incomplete output, 2 unavailable dependency.
No network or external document input. Does not write to observation files.
"""
from contextlib import closing
from datetime import date
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from deadline_engine import CaseInput, DeadlineEngine, DocumentType, NotificationMethod, Repository, init_db
from deadline_engine import ocr

SAMPLE = ROOT / "docs" / "ornek-belgeler" / "0-ideal-ornek-telefon.jpg"


def main() -> int:
    print("Kurgusal fotoğrafla teknik prova. Katılımcı veya uzman görüşü içermez.")
    status = ocr.ocr_status()
    if not status["available"]:
        print("ÇALIŞTIRILAMADI —", status["reason"])
        print("Türkçe Tesseract ve requirements-ocr.txt paketlerini kontrol edin.")
        return 2

    from PIL import Image
    import pytesseract

    print("Tesseract", str(pytesseract.get_tesseract_version()).splitlines()[0])
    print("Örnek", SAMPLE.name)
    # The additional probe deliberately forces LSTM. Production uses Tesseract's default.
    with Image.open(SAMPLE) as image:
        text = pytesseract.image_to_string(image, lang="tur", config="--oem 1 --psm 6",
                                           timeout=ocr.OCR_TIMEOUT_SECONDS)
    if not text.strip():
        print("BAŞARISIZ — Türkçe LSTM denemesi metin döndürmedi.")
        return 1
    print("Ayrı LSTM denemesi metin üretti (--oem 1). Bu kontrol doğruluk oranı ölçmez.")

    result = ocr.read_document(SAMPLE.read_bytes())
    actual = tuple(c.value if c else None for c in (
        result.document_type, result.notification_method, result.event_date))
    expected = ("GENERAL_PAYMENT_ORDER", "STANDARD", "2026-12-25")
    print("Uygulama akışı", result.text_source, *actual)
    if (actual != expected or result.extraction_issue or result.unreadable
            or not result.event_date.certain or not result.text_source.startswith("ocr")):
        print("BAŞARISIZ — Beklenen üç alan güvenilir biçimde okunamadı.", expected)
        return 1

    with closing(init_db()) as conn:
        engine = DeadlineEngine(Repository(conn))
        for confirmed, target in ((False, None), (True, date(2027, 1, 4))):
            case = CaseInput(
                document_type=DocumentType(actual[0]), notification_method=NotificationMethod(actual[1]),
                event_date=date.fromisoformat(actual[2]), user_confirmed=confirmed,
                document_period_days=result.document_period_days, extraction_issue=result.extraction_issue,
            )
            outcome = engine.calculate(case, today=date(2026, 12, 29))
            print("Teknik onay bayrağı", confirmed, "· Son gün", outcome.last_day or "yok")
            if outcome.last_day != target:
                print("BAŞARISIZ — Onay kontrolü veya tarih beklenenle uyuşmuyor.")
                return 1
    print("GEÇTİ — Kurgusal fotoğraf okundu. Onay öncesi tarih yok, onay sonrası 04.01.2027.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ocr.OcrUnavailable) as error:
        print("ÇALIŞTIRILAMADI —", error)
        raise SystemExit(2)
