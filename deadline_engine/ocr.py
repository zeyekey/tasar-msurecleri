"""Read a served document (photo or PDF) and suggest form fields (FG-01..FG-05, FG-16).

The result only *pre-fills* the confirmation form. Every value is shown to the user
with the line it came from, and the rule engine still runs only on values the user
confirmed (FG-07). Nothing is written to disk: the upload is processed in memory and
discarded (FOG-07).

Pipeline:
    1. PDF with a text layer -> take the text directly (no OCR).
    2. Image, or PDF without text -> Tesseract (``tur``) on the raw image; if the reading is
       unclear or incomplete, the page is cut out, straightened, cleaned and read again
       (FG-02).
    3. Rule-based extraction: document type from the title, method of service, and
       each date classified by the label on its own line. A date without a label is
       never assigned to a field (SG-UYR-01, SG-UYR-02).

OCR needs optional packages (``requirements-ocr.txt``) and the Tesseract program with
the Turkish language pack. :func:`ocr_status` reports whether they are available.
"""

from __future__ import annotations

import io
import os
import re
import shutil
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from .models import DocumentType, NotificationMethod

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_PDF_PAGES = 3
GOOD_CONFIDENCE = 70.0        # mean Tesseract word confidence considered readable
SURE_CONFIDENCE = 88.0        # above this one reading is enough; below, dates are read twice
MIN_TEXT_LAYER_CHARS = 40     # below this a PDF is treated as scanned
OCR_TIMEOUT_SECONDS = 40

MONTHS_TR = {
    "ocak": 1, "şubat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "haziran": 6,
    "temmuz": 7, "ağustos": 8, "eylül": 9, "ekim": 10, "kasım": 11, "aralık": 12,
}


class UnsupportedDocument(ValueError):
    """The upload is not a PDF, JPEG, PNG, WEBP or TIFF file."""


class OcrUnavailable(RuntimeError):
    """Optional OCR packages or the Tesseract program are missing."""


# --------------------------------------------------------------------------- results
@dataclass(frozen=True)
class Candidate:
    """A suggested value and the line of text it was found on."""

    value: str
    source_line: str
    certain: bool = True


@dataclass
class Extraction:
    """Suggestions for the confirmation form.

    Attributes:
        text_source: ``pdf_text``, ``ocr`` or ``ocr_preprocessed``.
        quality: ``good`` or ``low`` (low = suggest a new photo).
        mean_confidence: Mean Tesseract word confidence (0-100), ``None`` for text PDFs.
        unreadable: Field names that could not be read; the UI asks for a new photo.
        unlabeled_dates: Dates found without a label; shown, never assigned.
        lines: Text lines for the optional explanation; never returned to the page.
    """

    text_source: str
    quality: str
    mean_confidence: float | None
    document_type: Candidate | None = None
    notification_method: Candidate | None = None
    event_date: Candidate | None = None
    issue_date: Candidate | None = None
    read_date: Candidate | None = None
    period_expression: Candidate | None = None
    document_period_days: int | None = None
    extraction_issue: str | None = None
    unreadable: list[str] = field(default_factory=list)
    unlabeled_dates: list[Candidate] = field(default_factory=list)
    line_count: int = 0
    lines: list[str] = field(default_factory=list, repr=False)

    def to_json(self) -> dict[str, Any]:
        """Return a JSON-serialisable dict (the full text is deliberately left out)."""
        data = asdict(self)
        del data["lines"]
        return data


# --------------------------------------------------------------------------- text helpers
def tr_lower(text: str) -> str:
    """Lower-case Turkish text correctly (``I`` -> ``ı``, ``İ`` -> ``i``)."""
    return text.replace("I", "ı").replace("İ", "i").lower()


_NUMERIC_DATE = re.compile(r"(?<!\d)(\d{1,2})\s*[./-]\s*(\d{1,2})\s*[./-]\s*(\d{4})(?!\d)")
_TEXT_DATE = re.compile(
    r"(?<!\d)(\d{1,2})\s+(" + "|".join(MONTHS_TR) + r")\s+(\d{4})(?!\d)", re.IGNORECASE
)
# Match folded Turkish, including standalone labels such as "İtiraz süresi: 5 gündür".
_PERIOD = re.compile(
    r"\b((?:\d+|on\s*bes|bir|iki|uc|bes|yedi|on)\s*(?:\(\s*\w+\s*\))?\s*"
    r"(?:gun|hafta))(?:dur|dir|tir|tur)?\b"
)


def find_dates(line: str) -> list[date]:
    """Return valid dates written as ``07.12.2026``, ``7/12/2026`` or ``7 Aralık 2026``."""
    found: list[date] = []
    for d, m, y in _NUMERIC_DATE.findall(line):
        try:
            found.append(date(int(y), int(m), int(d)))
        except ValueError:
            continue
    for d, month, y in _TEXT_DATE.findall(tr_lower(line)):
        try:
            found.append(date(int(y), MONTHS_TR[tr_lower(month)], int(d)))
        except (ValueError, KeyError):
            continue
    return found


def _clean_lines(text: str) -> list[str]:
    return [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines() if ln.strip()]


def _first_line(lines: list[str], *needles: str) -> str | None:
    for ln in lines:
        low = tr_lower(ln)
        if any(n in low for n in needles):
            return ln
    return None


# --------------------------------------------------------------------------- field rules
OUT_OF_SCOPE_MARKERS = (
    "ceza mahkemesi", "idare mahkemesi", "vergi mahkemesi", "iddianame",
    "idari para cezası", "icra hukuk mahkemesi", "icra mahkemesi kararı", "vergi dairesi",
)


_FOLD = str.maketrans("ıöüçşğâîû", "ioucsgaiu")


def _fold(text: str) -> str:
    """Lower-case and drop Turkish accents, which OCR often loses (``EMRI`` = ``EMRİ``)."""
    return tr_lower(text).translate(_FOLD)


def _find_title(lines: list[str], *phrases: str) -> tuple[str, bool] | None:
    """Find a title phrase, tolerating one misread letter.

    Returns the line and whether the match was exact (ignoring accents). Exact matches
    on any line win over near matches.
    """
    folded = [_fold(ln) for ln in lines]
    wanted = [_fold(p) for p in phrases]
    for line, low in zip(lines, folded):
        if any(p in low for p in wanted):
            return line, True
    for line, low in zip(lines, folded):
        for p in wanted:
            for i in range(len(low) - len(p) + 1):
                if sum(x != y for x, y in zip(p, low[i:i + len(p)])) == 1:
                    return line, False
    return None


def detect_document_type(lines: list[str]) -> Candidate:
    """Detect the document type from its title and form (FG-16).

    A title with one misread letter is still recognised, but marked uncertain. This
    matters most for "kambiyo": missing it would suggest 7 days instead of 5.
    """
    def found(kind: DocumentType, *hits: tuple[str, bool]) -> Candidate:
        return Candidate(kind.value, hits[0][0], certain=all(exact for _, exact in hits))

    # Scope wins even when the title also contains "Ödeme emri".
    out_of_scope = _find_title(lines, *OUT_OF_SCOPE_MARKERS)
    if out_of_scope:
        return found(DocumentType.OUT_OF_SCOPE, out_of_scope)
    for line in lines:
        if re.search(r"\b(?:kesindir|kesin olarak karar verildi|istinaf yolu kapali(?:dir)?)\b", _fold(line)):
            return Candidate(DocumentType.OUT_OF_SCOPE.value, line)

    order = _find_title(lines, "ödeme emri")
    if order:
        forms = {}
        for line in lines:
            for number in re.findall(r"\bornek\s*(?:no(?:su)?\.?|numarasi)\s*[:.]?\s*(\d+)\b", _fold(line)):
                forms[number] = line
        bill = _find_title(lines, "kambiyo")
        general = _find_title(lines, "genel haciz")
        if (set(forms) - {"7", "10"} or
                (("10" in forms or bill) and ("7" in forms or general))):
            return Candidate(DocumentType.UNKNOWN.value, next(iter(forms.values()), order[0]), False)
        if "10" in forms:
            return found(DocumentType.BILL_PAYMENT_ORDER, (forms["10"], True), order)
        if bill:
            return found(DocumentType.BILL_PAYMENT_ORDER, bill, order)
        return found(DocumentType.GENERAL_PAYMENT_ORDER, order)
    court = _find_title(lines, "hukuk mahkemesi")
    judgment = _find_title(lines, "gerekçeli karar")
    appeal = _find_title(lines, "istinaf")
    text = _fold("\n".join(lines))
    if judgment and (court or appeal):
        return found(DocumentType.CIVIL_JUDGMENT, court or judgment, judgment)
    if "karar" in text and "mahkemesi" in text and (court or appeal):
        return found(DocumentType.CIVIL_JUDGMENT, court or appeal)  # type: ignore[arg-type]
    return Candidate(DocumentType.UNKNOWN.value, "", certain=False)


_METHOD_RULES: list[tuple[NotificationMethod, tuple[str, ...]]] = [
    (NotificationMethod.ELECTRONIC, ("e-tebligat", "elektronik tebligat", "elektronik adres",
                                     "ulusal elektronik tebligat", "uets")),
    (NotificationMethod.DOOR_AFFIX, ("21/1", "kapısına yapıştır", "kapıya yapıştır",
                                     "muhtarlığa teslim", "muhtara teslim")),
    (NotificationMethod.STANDARD, ("tebliğ tarihi", "tebellüğ", "bizzat", "teslim alan",
                                   "imzasına tebliğ")),
]


def detect_method(lines: list[str]) -> Candidate | None:
    """Detect how the document was served; ``certain`` is False if several cues match."""
    hits: list[tuple[NotificationMethod, str]] = []
    for method, needles in _METHOD_RULES:
        line = _first_line(lines, *needles)
        if line is not None:
            hits.append((method, line))
    if not hits:
        return None
    method, line = hits[0]
    certain = len({m for m, _ in hits} - {NotificationMethod.STANDARD}) <= 1
    return Candidate(method.value, line, certain=certain)


# Label keywords per date field, checked in this order on the date's own line.
_DATE_LABELS: list[tuple[str, tuple[str, ...]]] = [
    ("issue_date", ("düzenleme", "düzenlenme", "tanzim", "karar tarihi")),
    ("read_date", ("okunma", "okundu", "açılma", "açıldı")),
    ("door_date", ("yapıştır",)),
    ("arrival_date", ("ulaşma", "ulaştı", "ulaştığı", "elektronik adrese")),
    ("service_date", ("tebliğ tarihi", "tebellüğ", "teslim tarihi", "tebliğ edildi",
                      "teslim edildi", "tebliğ olundu")),
]


def classify_dates(lines: list[str]) -> tuple[dict[str, Candidate], list[Candidate]]:
    """Map labelled dates to fields; unlabelled dates are returned separately."""
    labelled: dict[str, Candidate] = {}
    unlabeled: list[Candidate] = []
    for ln in lines:
        dates = find_dates(ln)
        if not dates:
            continue
        low = tr_lower(ln)
        label = next((name for name, needles in _DATE_LABELS if any(n in low for n in needles)), None)
        if label is None:
            unlabeled.extend(Candidate(d.isoformat(), ln, certain=False) for d in dates)
            continue
        if label in labelled:
            # The same label twice with different dates is ambiguous: keep it, but uncertain.
            prev = labelled[label]
            if prev.value != dates[0].isoformat():
                labelled[label] = Candidate(prev.value, prev.source_line, certain=False)
            continue
        labelled[label] = Candidate(dates[0].isoformat(), ln, certain=len(set(dates)) == 1)
    return labelled, unlabeled


_DURATION_NUMBERS = {
    "bir": 1, "iki": 2, "uc": 3, "bes": 5, "yedi": 7, "on": 10, "onbes": 15,
}


def _duration_days(expression: str) -> int | None:
    """Normalise an explicit duration; inconsistent numbers are never guessed."""
    compact = _fold(expression).replace(" ", "")
    parts = re.fullmatch(r"(\w+)(?:\((\w+)\))?(gun|hafta)", compact)
    if parts is None:
        return None

    def number(token: str) -> int | None:
        return int(token) if token.isdecimal() and len(token) < 5 else _DURATION_NUMBERS.get(token)

    value = number(parts[1])
    if not value or (parts[2] and number(parts[2]) != value):
        return None
    return value * (7 if parts[3] == "hafta" else 1)


def _read_period(lines: list[str], result: Extraction) -> None:
    """Keep payment-only text informational. Compare only explicit objections/appeals."""
    fallback = None
    days: set[int] = set()
    for i, line in enumerate(lines):
        if (i and _PERIOD.match(_fold(line))
                and re.search(r"\b(?:itiraz|istinaf) suresi\s*:?\s*$", _fold(lines[i - 1]))):
            line = lines[i - 1] + " " + line
        # Do not attach a payment deadline from the previous sentence to an objection.
        for clause in re.split(r"[,;.!?]|\bve\b", line, flags=re.I):
            folded = _fold(clause)
            matches = list(_PERIOD.finditer(folded))
            if not matches:
                continue
            if fallback is None:
                first = matches[0]
                fallback = Candidate(tr_lower(clause[first.start(1):first.end(1)]), line, certain=False)
            keys = list(re.finditer(r"\b(?:itiraz|istinaf)", folded))
            if not keys:
                continue
            # In a mixed clause, a duration that belongs to the payment alone
            # must not be substituted for a missing objection period.
            payment = list(re.finditer(r"\bode\w*", folded))
            for match in matches:
                def distance(key: re.Match) -> int:
                    return max(match.start() - key.end(), key.start() - match.end(), 0)

                if payment and min(map(distance, payment)) < min(map(distance, keys)):
                    continue
                expression = tr_lower(clause[match.start(1):match.end(1)])
                value = _duration_days(expression)
                if value is None:
                    result.extraction_issue = "CONFLICTING_EVIDENCE"
                else:
                    days.add(value)
                if result.period_expression is None:
                    result.period_expression = Candidate(expression, line, certain=value is not None)
    if len(days) > 1:
        result.extraction_issue = "CONFLICTING_EVIDENCE"
    elif days:
        result.document_period_days = days.pop()
    if result.period_expression is None:
        result.period_expression = fallback


def extract_fields(text: str, text_source: str = "pdf_text",
                   mean_confidence: float | None = None) -> Extraction:
    """Turn document text into form suggestions. Pure function, used by tests.

    The event date is chosen to match the detected method: arrival at the e-address
    for e-Tebligat (SG-SÜR-07), the affixing date for TK m. 21/1 (SG-SÜR-08), otherwise
    the service date. The issue date is returned separately and never used as the
    event date (SG-UYR-02).
    """
    lines = _clean_lines(text)
    quality = "good" if mean_confidence is None or mean_confidence >= GOOD_CONFIDENCE else "low"
    result = Extraction(text_source=text_source, quality=quality,
                        mean_confidence=mean_confidence, line_count=len(lines), lines=lines)
    result.document_type = detect_document_type(lines)
    result.notification_method = detect_method(lines)
    labelled, result.unlabeled_dates = classify_dates(lines)
    result.issue_date = labelled.get("issue_date")
    result.read_date = labelled.get("read_date")

    method = result.notification_method.value if result.notification_method else None
    event_key = {
        NotificationMethod.ELECTRONIC.value: "arrival_date",
        NotificationMethod.DOOR_AFFIX.value: "door_date",
    }.get(method or "", "service_date")
    result.event_date = labelled.get(event_key)

    _read_period(lines, result)
    if result.document_type.value == DocumentType.OUT_OF_SCOPE:
        result.extraction_issue = "OUT_OF_SCOPE"
    elif result.document_type.value == DocumentType.UNKNOWN and result.document_type.source_line:
        result.extraction_issue = "CONFLICTING_EVIDENCE"

    if quality == "low":
        if result.event_date is None:
            result.unreadable.append("event_date")
        if result.document_type.value == DocumentType.UNKNOWN.value:
            result.unreadable.append("document_type")
    return result


# --------------------------------------------------------------------------- OCR
def _tesseract_cmd() -> str | None:
    """Locate the Tesseract program (env ``TESSERACT_CMD``, PATH, usual Windows folder)."""
    candidates = [os.environ.get("TESSERACT_CMD"), shutil.which("tesseract"),
                  r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                  r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"]
    for c in candidates:
        if c and Path(c).exists():
            return c
    return None


def pdf_text_available() -> bool:
    """Text PDFs can be read even without the Tesseract binary."""
    try:
        import pdfplumber  # noqa: F401
    except ImportError:
        return False
    return True


def ocr_status() -> dict[str, Any]:
    """Report whether uploads can be read: ``{"available": bool, "reason": str}``."""
    try:
        import cv2  # noqa: F401
        import pdfplumber  # noqa: F401
        import pypdfium2  # noqa: F401
        import pytesseract
        from PIL import Image  # noqa: F401
    except ImportError as exc:
        return {"available": False, "reason": f"missing Python package: {exc.name}"}
    cmd = _tesseract_cmd()
    if cmd is None:
        return {"available": False, "reason": "Tesseract program not found"}
    pytesseract.pytesseract.tesseract_cmd = cmd
    try:
        langs = pytesseract.get_languages(config="")
    except Exception as exc:  # noqa: BLE001 - any failure means OCR is not usable
        return {"available": False, "reason": f"Tesseract failed: {exc}"}
    if "tur" not in langs:
        return {"available": False, "reason": "Turkish language pack (tur) not installed"}
    return {"available": True, "reason": ""}


def detect_kind(data: bytes) -> str:
    """Return ``pdf`` or ``image`` from the file signature, else raise."""
    if data.startswith(b"%PDF"):
        return "pdf"
    signatures = (b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n", b"II*\x00", b"MM\x00*")
    if data.startswith(signatures) or (data[:4] == b"RIFF" and data[8:12] == b"WEBP"):
        return "image"
    raise UnsupportedDocument("only PDF, JPEG, PNG, WEBP or TIFF files are accepted")


def _ocr_image(image: Any) -> tuple[str, float]:
    """Run Tesseract on a PIL image; return text and mean word confidence."""
    import pytesseract

    data = pytesseract.image_to_data(image, lang="tur", config="--psm 6",
                                     output_type=pytesseract.Output.DICT,
                                     timeout=OCR_TIMEOUT_SECONDS)
    confs = [float(c) for c, w in zip(data["conf"], data["text"]) if float(c) >= 0 and w.strip()]
    mean = sum(confs) / len(confs) if confs else 0.0
    lines: dict[tuple[int, int, int], list[str]] = {}
    for i, word in enumerate(data["text"]):
        if word.strip():
            key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
            lines.setdefault(key, []).append(word)
    text = "\n".join(" ".join(words) for _, words in sorted(lines.items()))
    return text, mean


def _preprocess(image: Any) -> Any:
    """Grayscale, upscale small photos, even out lighting and binarise (FG-02)."""
    import cv2
    import numpy as np
    from PIL import Image

    gray = cv2.cvtColor(np.array(image.convert("RGB")), cv2.COLOR_RGB2GRAY)
    if gray.shape[1] < 1600:
        gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    gray = cv2.medianBlur(gray, 3)
    binary = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                   cv2.THRESH_BINARY, 31, 15)
    return Image.fromarray(binary)


def _load_image(data: bytes) -> Any:
    from PIL import Image, ImageOps

    Image.MAX_IMAGE_PIXELS = 40_000_000  # refuse decompression bombs
    image = Image.open(io.BytesIO(data))
    image = ImageOps.exif_transpose(image).convert("RGB")
    longest = max(image.size)
    if longest > 4000:
        scale = 4000 / longest
        image = image.resize((int(image.width * scale), int(image.height * scale)))
    return image


def _find_page(image: Any) -> Any | None:
    """Cut the sheet out of a photo and straighten its perspective (FG-02).

    Looks for the largest bright four-sided area. Returns ``None`` when no clear page
    is found, or when the page already fills the picture.
    """
    import cv2
    import numpy as np
    from PIL import Image

    rgb = np.array(image)
    scale = 1000 / max(rgb.shape[:2])
    small = cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    # The brightest channel keeps coloured banners part of the page.
    bright = cv2.GaussianBlur(small.max(axis=2), (9, 9), 0)
    _, mask = cv2.threshold(bright, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    contour = max(contours, key=cv2.contourArea)
    share = cv2.contourArea(contour) / mask.size
    if not 0.08 <= share <= 0.95:
        return None
    hull = cv2.convexHull(contour)
    quad = cv2.approxPolyDP(hull, 0.03 * cv2.arcLength(hull, True), True)
    if len(quad) != 4 or cv2.contourArea(quad) < 0.85 * cv2.contourArea(hull):
        return None
    pts = quad.reshape(4, 2).astype(np.float32) / scale
    # Order the corners by angle around the centre, starting at the top left.
    centre = pts.mean(axis=0)
    pts = pts[np.argsort(np.arctan2(pts[:, 1] - centre[1], pts[:, 0] - centre[0]))]
    pts = np.roll(pts, -int(np.argmin(pts.sum(axis=1))), axis=0)
    width = max(np.linalg.norm(pts[1] - pts[0]), np.linalg.norm(pts[2] - pts[3]))
    height = max(np.linalg.norm(pts[3] - pts[0]), np.linalg.norm(pts[2] - pts[1]))
    if min(width, height) < 200:
        return None
    zoom = min(2.0, max(1.0, 2400 / max(width, height)))  # enlarge a small page for Tesseract
    w, h = int(width * zoom), int(height * zoom)
    target = np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], dtype=np.float32)
    matrix = cv2.getPerspectiveTransform(pts, target)
    return Image.fromarray(cv2.warpPerspective(rgb, matrix, (w, h), flags=cv2.INTER_CUBIC))


def _smooth(image: Any) -> Any:
    """Grayscale with even lighting; the blur removes screen pixels and moire patterns."""
    import cv2
    import numpy as np
    from PIL import Image

    gray = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2GRAY)
    gray = cv2.GaussianBlur(gray, (0, 0), max(1.0, max(gray.shape) / 2000))
    background = cv2.medianBlur(cv2.resize(gray, None, fx=0.125, fy=0.125,
                                           interpolation=cv2.INTER_AREA), 31)
    background = cv2.resize(background, (gray.shape[1], gray.shape[0]))
    return Image.fromarray(cv2.divide(gray, np.maximum(background, 1), scale=255))


def _shrink(image: Any, factor: float = 0.7) -> Any:
    """Scale down; Tesseract sometimes misreads a line at one size but not another."""
    return image.resize((int(image.width * factor), int(image.height * factor)))


def _is_complete(extraction: Extraction) -> bool:
    """True if a reading is very clear and holds the type, method and event date."""
    return ((extraction.mean_confidence or 0.0) >= SURE_CONFIDENCE and extraction.event_date is not None
            and extraction.notification_method is not None
            and extraction.document_type is not None
            and extraction.document_type.value != DocumentType.UNKNOWN.value)


def _field_score(extraction: Extraction) -> tuple[int, float]:
    """Rank readings: recognised type first, then number of fields, then confidence."""
    known = (extraction.document_type is not None
             and extraction.document_type.value != DocumentType.UNKNOWN.value)
    fields = (extraction.event_date, extraction.notification_method,
              extraction.issue_date, extraction.period_expression)
    return 2 * known + sum(f is not None for f in fields), extraction.mean_confidence or 0.0


def _read_images(images: list[Any]) -> Extraction:
    """Read page images, trying harder only when the first reading is incomplete.

    Order: raw image; then the straightened page, evened-out lighting, binarisation;
    then the same page turned by 180 and 90 degrees. Stops at the first complete
    reading. A misread date is worse than a missing one, so a date is marked uncertain
    (the page then asks the user to check it, FG-07) when readings disagree on it, or
    when it was seen only once in a reading below ``SURE_CONFIDENCE``.
    """
    from PIL import Image

    readings: list[Extraction] = []

    def attempt(pages: list[Any], source: str) -> bool:
        texts, confs = zip(*(_ocr_image(page) for page in pages))
        mean = round(sum(confs) / len(confs), 1)
        readings.append(extract_fields("\n".join(texts), source, mean))
        return _is_complete(readings[-1])

    def search() -> None:
        if attempt(images, "ocr"):
            return
        pages = [_find_page(img) or img for img in images]
        if attempt([_smooth(p) for p in pages], "ocr_preprocessed"):
            return
        if attempt([_preprocess(p) for p in pages], "ocr_preprocessed"):
            return
        if any(r.document_type is not None
               and r.document_type.value != DocumentType.UNKNOWN.value for r in readings):
            return  # the title was readable, so the picture is the right way up
        for turn in (Image.Transpose.ROTATE_180, Image.Transpose.ROTATE_90,
                     Image.Transpose.ROTATE_270):
            turned = [p.transpose(turn) for p in pages]
            if attempt([_smooth(p) for p in turned], "ocr_preprocessed"):
                return
            if readings[-1].quality == "good":
                # Right way up, but a field (often the title line) was misread: give this
                # direction the same further attempts as an upright photo.
                for clean in (lambda p: p, _preprocess, lambda p: _smooth(_shrink(p))):
                    if attempt([clean(p) for p in turned], "ocr_preprocessed"):
                        return
                return

    search()
    best = max(readings, key=_field_score)
    # Do not silently drop a veto or choose a duration when OCR passes disagree.
    types = {r.document_type.value for r in readings if r.document_type
             and r.document_type.value != DocumentType.UNKNOWN.value}
    periods = {r.document_period_days for r in readings if r.document_period_days is not None}
    if DocumentType.OUT_OF_SCOPE.value in types:
        best.extraction_issue = "OUT_OF_SCOPE"
    elif len(types) > 1 or len(periods) > 1 or any(r.extraction_issue for r in readings):
        best.extraction_issue = "CONFLICTING_EVIDENCE"
    elif len(periods) == 1 and best.document_period_days is None:
        source = next(r for r in readings if r.document_period_days)
        best.document_period_days = source.document_period_days
        best.period_expression = source.period_expression
    for name in ("event_date", "issue_date"):
        chosen: Candidate | None = getattr(best, name)
        if chosen is None:
            continue
        seen = [getattr(r, name).value for r in readings if getattr(r, name) is not None]
        agreed = len(set(seen)) == 1
        clear = (best.mean_confidence or 0.0) >= SURE_CONFIDENCE or len(seen) > 1
        if not (agreed and clear):
            setattr(best, name, Candidate(chosen.value, chosen.source_line, certain=False))
    return best


def read_document(data: bytes) -> Extraction:
    """Read an uploaded document held in memory and suggest form fields.

    Raises:
        UnsupportedDocument: Wrong file type or too large.
        OcrUnavailable: OCR is needed but its packages or Tesseract are missing.
    """
    if len(data) > MAX_UPLOAD_BYTES:
        raise UnsupportedDocument("file is larger than 10 MB")
    kind = detect_kind(data)

    if kind == "pdf":
        try:
            import pdfplumber
        except ImportError as exc:
            raise OcrUnavailable("missing Python package: pdfplumber") from exc
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            pages = pdf.pages[:MAX_PDF_PAGES]
            text = "\n".join((p.extract_text() or "") for p in pages)
        if len(text.strip()) >= MIN_TEXT_LAYER_CHARS:
            return extract_fields(text, "pdf_text", None)
        status = ocr_status()
        if not status["available"]:
            raise OcrUnavailable(status["reason"])
        import pypdfium2

        pdf_doc = pypdfium2.PdfDocument(data)
        try:
            images = [pdf_doc[i].render(scale=300 / 72).to_pil().convert("RGB")
                      for i in range(min(len(pdf_doc), MAX_PDF_PAGES))]
        finally:
            pdf_doc.close()
    else:
        status = ocr_status()
        if not status["available"]:
            raise OcrUnavailable(status["reason"])
        images = [_load_image(data)]

    return _read_images(images)
