"""Tests for reading uploaded documents (deadline_engine/ocr.py).

All documents are fictional; names, file numbers and dates are invented.
Field extraction is tested on plain text. The image and PDF tests run only when the
optional OCR packages and Tesseract with Turkish are installed.
"""

from __future__ import annotations

import io
from datetime import date
from pathlib import Path

import pytest

from deadline_engine import ocr
from deadline_engine.ocr import extract_fields, find_dates, read_document

GENERAL_STANDARD = """\
T.C.
ESKİŞEHİR 9. İCRA DAİRESİ
ÖDEME EMRİ
(Genel haciz yolu ile takiplerde)
Dosya No: 2026/00001 Esas
Borçlu: Kurgusal Borçlu
Borcunuzu tebliğden itibaren 10 gün içinde ödemeniz, borca itirazınızı 7 gün içinde bildirmeniz ihtar olunur.
Düzenleme tarihi: 02.12.2026
TEBLİĞ MAZBATASI
Tebliğ tarihi: 07.12.2026
Teslim alan: Muhatabın kendisi (bizzat)
"""

BILL_DOOR = """\
ESKİŞEHİR 4. İCRA DAİRESİ
KAMBİYO SENETLERİNE MAHSUS HACİZ YOLUYLA TAKİPTE ÖDEME EMRİ
Borca itirazınızı 5 gün içinde icra mahkemesine bildirmeniz gerekir.
Düzenleme tarihi: 20.12.2026
Muhatap adreste bulunamadığından tebligat 21/1 maddesi gereğince muhtara teslim edilmiş,
ihbarname kapısına yapıştırılmıştır.
Yapıştırma tarihi: 27.12.2026
"""

GENERAL_ELECTRONIC = """\
ÖDEME EMRİ
Genel haciz yoluyla takip
Borca itirazınızı 7 gün içinde bildirebilirsiniz.
Düzenleme tarihi: 28.11.2026
e-Tebligat bilgileri
Elektronik adrese ulaşma tarihi: 01.12.2026
Okunma tarihi: 03.12.2026
"""

CIVIL_JUDGMENT = """\
T.C.
ESKİŞEHİR 3. ASLİYE HUKUK MAHKEMESİ
GEREKÇELİ KARAR
Karar tarihi: 30.06.2026
Kararın tebliğinden itibaren 2 hafta içinde istinaf yolu açık olmak üzere karar verildi.
7 Temmuz 2026 tarihinde hazırlandı.
Tebliğ tarihi: 13 Temmuz 2026
"""

MISSING_DATE = """\
ESKİŞEHİR 9. İCRA DAİRESİ
ÖDEME EMRİ
Borca itirazınızı 7 gün içinde bildirmeniz ihtar olunur.
Düzenleme tarihi: 02.12.2026
Eskişehir, 05.12.2026
"""

CRIMINAL = """\
T.C.
ESKİŞEHİR 2. ASLİYE CEZA MAHKEMESİ
DURUŞMA DAVETİYESİ
Tebliğ tarihi: 10.12.2026
"""


@pytest.mark.parametrize(("line", "expected"), [
    ("Tebliğ tarihi: 07.12.2026", [date(2026, 12, 7)]),
    ("Tarih 7/12/2026", [date(2026, 12, 7)]),
    ("7 Aralık 2026 tarihinde", [date(2026, 12, 7)]),
    ("13 TEMMUZ 2026", [date(2026, 7, 13)]),
    ("31.02.2026 geçersiz", []),
    ("Dosya No: 2026/00001", []),
])
def test_t80_find_dates(line: str, expected: list[date]) -> None:
    """T-80: numeric and written Turkish dates are found; invalid ones are ignored."""
    assert find_dates(line) == expected


def test_t81_general_order_delivered_in_person() -> None:
    """T-81: type, method, service date and issue date are separated (SG-UYR-02)."""
    r = extract_fields(GENERAL_STANDARD)
    assert r.document_type is not None and r.document_type.value == "GENERAL_PAYMENT_ORDER"
    assert r.notification_method is not None and r.notification_method.value == "STANDARD"
    assert r.event_date is not None and r.event_date.value == "2026-12-07"
    assert r.event_date.source_line == "Tebliğ tarihi: 07.12.2026"
    assert r.issue_date is not None and r.issue_date.value == "2026-12-02"
    # The objection period is chosen, not the 10-day payment period on the same line.
    assert r.period_expression is not None and r.period_expression.value == "7 gün"


def test_t82_bill_order_door_affixing() -> None:
    """T-82: kambiyo order; the affixing date is the event (SG-SÜR-08)."""
    r = extract_fields(BILL_DOOR)
    assert r.document_type.value == "BILL_PAYMENT_ORDER"
    assert r.notification_method.value == "DOOR_AFFIX"
    assert r.event_date.value == "2026-12-27"
    assert r.issue_date.value == "2026-12-20"
    assert r.period_expression.value == "5 gün"


def test_t83_electronic_arrival_not_read_date() -> None:
    """T-83: e-Tebligat; arrival is the event, the read date is separate (SG-SÜR-07)."""
    r = extract_fields(GENERAL_ELECTRONIC)
    assert r.notification_method.value == "ELECTRONIC"
    assert r.event_date.value == "2026-12-01"
    assert r.read_date.value == "2026-12-03"
    assert r.issue_date.value == "2026-11-28"


def test_t84_civil_judgment_written_dates() -> None:
    """T-84: civil judgment; decision date is not the service date."""
    r = extract_fields(CIVIL_JUDGMENT)
    assert r.document_type.value == "CIVIL_JUDGMENT"
    assert r.event_date.value == "2026-07-13"
    assert r.issue_date.value == "2026-06-30"
    assert r.period_expression.value == "2 hafta"
    # "7 Temmuz 2026 tarihinde hazırlandı" has no known label: shown, never assigned.
    assert [c.value for c in r.unlabeled_dates] == ["2026-07-07"]


def test_t85_missing_service_date_is_not_guessed() -> None:
    """T-85: without a labelled service date the event date stays empty (SG-UYR-01)."""
    r = extract_fields(MISSING_DATE)
    assert r.event_date is None
    assert r.issue_date.value == "2026-12-02"
    assert [c.value for c in r.unlabeled_dates] == ["2026-12-05"]


def test_t86_out_of_scope_document() -> None:
    """T-86: a criminal court document is out of scope (SG-UYR-06)."""
    assert extract_fields(CRIMINAL).document_type.value == "OUT_OF_SCOPE"


def test_t87_unknown_document() -> None:
    """T-87: text without known markers gives UNKNOWN and no method (FG-16)."""
    r = extract_fields("Sayın ilgili,\nToplantı 12.12.2026 tarihindedir.")
    assert r.document_type.value == "UNKNOWN"
    assert r.notification_method is None
    assert r.event_date is None


def test_t88_low_confidence_marks_fields_unreadable() -> None:
    """T-88: low OCR confidence + missing fields -> ask for a new photo (FG-03)."""
    r = extract_fields("ÖD3ME EMR| ?? 0?.1?.2O26", text_source="ocr", mean_confidence=41.0)
    assert r.quality == "low"
    assert "event_date" in r.unreadable and "document_type" in r.unreadable


def test_t89_json_has_no_full_text() -> None:
    """T-89: the API response holds field suggestions only, not the document text (FOG-07)."""
    data = extract_fields(GENERAL_STANDARD).to_json()
    assert "Kurgusal Borçlu" not in str(data)


@pytest.mark.parametrize(("data", "kind"), [
    (b"%PDF-1.7 ...", "pdf"),
    (b"\xff\xd8\xff\xe0....", "image"),
    (b"\x89PNG\r\n\x1a\n....", "image"),
])
def test_t90_file_signature(data: bytes, kind: str) -> None:
    """T-90: the file type is taken from its signature, not its name."""
    assert ocr.detect_kind(data) == kind


def test_t91_unsupported_and_too_large() -> None:
    """T-91: other file types and files over 10 MB are refused."""
    with pytest.raises(ocr.UnsupportedDocument):
        read_document(b"MZ\x90\x00 not a document")
    with pytest.raises(ocr.UnsupportedDocument):
        read_document(b"%PDF" + b"0" * ocr.MAX_UPLOAD_BYTES)


# --------------------------------------------------------------------------- real files
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
]
FONT = next((f for f in FONT_CANDIDATES if Path(f).exists()), None)
needs_ocr = pytest.mark.skipif(not ocr.ocr_status()["available"] or FONT is None,
                               reason="OCR packages, Tesseract (tur) or a font not available")


def _render_png(text: str) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.truetype(FONT, 30)
    lines = text.splitlines()
    img = Image.new("RGB", (1700, 60 + 48 * len(lines)), "white")
    draw = ImageDraw.Draw(img)
    for i, ln in enumerate(lines):
        draw.text((40, 30 + 48 * i), ln, fill="black", font=font)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


@needs_ocr
def test_t92_photo_is_read_with_tesseract() -> None:
    """T-92: a clean image of a fictional payment order is read end to end."""
    r = read_document(_render_png(GENERAL_STANDARD))
    assert r.text_source in ("ocr", "ocr_preprocessed")
    assert r.document_type.value == "GENERAL_PAYMENT_ORDER"
    assert r.event_date is not None and r.event_date.value == "2026-12-07"
    assert r.issue_date is not None and r.issue_date.value == "2026-12-02"


@pytest.mark.skipif(FONT is None, reason="no TrueType font with Turkish letters")
def test_t93_pdf_text_layer_without_ocr() -> None:
    """T-93: a PDF with a text layer is read directly, without OCR."""
    pytest.importorskip("pdfplumber")
    reportlab = pytest.importorskip("reportlab")
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas

    assert reportlab
    pdfmetrics.registerFont(TTFont("TestFont", FONT))
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFont("TestFont", 11)
    for i, ln in enumerate(GENERAL_ELECTRONIC.splitlines()):
        c.drawString(50, 800 - 18 * i, ln)
    c.save()
    r = read_document(buf.getvalue())
    assert r.text_source == "pdf_text"
    assert r.notification_method.value == "ELECTRONIC"
    assert r.event_date.value == "2026-12-01"


def _tilted_photo(angle: float, turn: int = 0) -> bytes:
    """The fictional order as a small, tilted sheet on a dark background."""
    from PIL import Image

    page = Image.open(io.BytesIO(_render_png(GENERAL_STANDARD)))
    photo = Image.new("RGB", (page.width + 900, page.height + 1100), (50, 55, 60))
    photo.paste(page, (450, 550))
    photo = photo.rotate(angle + turn, expand=turn % 180 != 0, fillcolor=(50, 55, 60),
                         resample=Image.Resampling.BICUBIC)
    buf = io.BytesIO()
    photo.save(buf, "JPEG", quality=85)
    return buf.getvalue()


@needs_ocr
@pytest.mark.parametrize(("angle", "turn"), [(8, 0), (-8, 0), (0, 180), (0, 90)])
def test_t100_tilted_or_turned_photo(monkeypatch: pytest.MonkeyPatch, angle: float,
                                     turn: int) -> None:
    """T-100: tilted, upside-down and sideways photos are straightened and read (FG-02)."""
    original = ocr._ocr_image

    def logged(image: object) -> tuple[str, float]:
        text, mean = original(image)
        print(f"[{mean:.1f}] {text[:200]!r}")  # pytest shows this only when the test fails
        return text, mean

    monkeypatch.setattr(ocr, "_ocr_image", logged)
    r = read_document(_tilted_photo(angle, turn))
    assert r.document_type.value == "GENERAL_PAYMENT_ORDER", r.to_json()
    assert r.event_date is not None and r.event_date.value == "2026-12-07"


def _fake_readings(monkeypatch: pytest.MonkeyPatch, *results: tuple[str, float]) -> None:
    """Replace Tesseract with fixed (text, confidence) answers; the last one repeats."""
    queue = list(results)
    monkeypatch.setattr(ocr, "_ocr_image", lambda _: queue.pop(0) if len(queue) > 1 else queue[0])


@pytest.mark.parametrize(("first", "second", "certain"), [
    ("07.12.2026", "07.12.2026", True),    # both readings agree
    ("07.12.2029", "07.12.2026", False),   # they disagree: the user must check
])
def test_t101_dates_are_read_twice(monkeypatch: pytest.MonkeyPatch, first: str,
                                   second: str, certain: bool) -> None:
    """T-101: below SURE_CONFIDENCE a date counts as certain only if readings agree."""
    image_module = pytest.importorskip("PIL.Image")
    pytest.importorskip("cv2")
    _fake_readings(monkeypatch, (GENERAL_STANDARD.replace("07.12.2026", first), 78.0),
                   (GENERAL_STANDARD.replace("07.12.2026", second), 80.0))
    r = ocr._read_images([image_module.new("RGB", (400, 600), "white")])
    assert r.event_date is not None and r.event_date.certain is certain


@pytest.mark.parametrize(("text", "kind", "certain"), [
    ("ODEME EMRI", "GENERAL_PAYMENT_ORDER", True),        # accents lost
    ("ÖDENE EMRİ", "GENERAL_PAYMENT_ORDER", False),       # one letter misread
    ("ÖDEME EMRİ\nKAMBİYQ SENETLERİ", "BILL_PAYMENT_ORDER", False),
    ("ÖDXNE EMRİ", "UNKNOWN", False),                     # two letters: not guessed
])
def test_t102_misread_title(text: str, kind: str, certain: bool) -> None:
    """T-102: one misread title letter is tolerated but flagged; two are not (FG-16)."""
    found = ocr.detect_document_type(text.splitlines())
    assert (found.value, found.certain) == (kind, certain)


def test_t103_turned_photo_with_misread_title(monkeypatch: pytest.MonkeyPatch) -> None:
    """T-103: a clear reading of a turned photo with a broken title is tried again (FG-02)."""
    image_module = pytest.importorskip("PIL.Image")
    pytest.importorskip("cv2")
    broken = GENERAL_STANDARD.replace("ÖDEME EMRİ", "OBEWE FMR")
    _fake_readings(monkeypatch, ("xx", 25.0), ("xx", 25.0), ("xx", 25.0),
                   (broken, 94.0), (GENERAL_STANDARD, 94.0))
    r = ocr._read_images([image_module.new("RGB", (400, 600), "white")])
    assert r.document_type is not None and r.document_type.value == "GENERAL_PAYMENT_ORDER"
    assert r.event_date is not None and r.event_date.certain
