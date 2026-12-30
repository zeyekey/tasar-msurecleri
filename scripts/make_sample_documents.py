"""Generate fictional sample documents for the upload demo and the usability test.

Every file carries a red "KURGUSAL ÖRNEK – GERÇEK BELGE DEĞİLDİR" banner. Names, file
numbers and dates are invented; the layout is simplified and does not copy any
official form.

Usage:
    python scripts/make_sample_documents.py [output_dir]   # default: docs/ornek-belgeler
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

BANNER = "KURGUSAL ÖRNEK – GERÇEK BELGE DEĞİLDİR"
FONTS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf",
         "/System/Library/Fonts/Supplemental/Arial.ttf"]

SAMPLES: dict[str, str] = {
    "1-odeme-emri-elden": """\
T.C.
ESKİŞEHİR 9. İCRA DAİRESİ
ÖDEME EMRİ
(Genel haciz yolu ile takiplerde)
Dosya No: 2026/00001 Esas
Borçlu: Kurgusal Borçlu
Borcunuzu tebliğden itibaren 7 gün içinde ödemeniz, borca itirazınızı 7 gün içinde bildirmeniz ihtar olunur.
Düzenleme tarihi: 02.12.2026
TEBLİĞ MAZBATASI
Tebliğ tarihi: 07.12.2026
Teslim alan: Muhatabın kendisi (bizzat)""",
    "2-kambiyo-kapiya-yapistirma": """\
ESKİŞEHİR 4. İCRA DAİRESİ
KAMBİYO SENETLERİNE MAHSUS HACİZ YOLUYLA TAKİPTE ÖDEME EMRİ
Dosya No: 2026/00002 Esas
Borca itirazınızı 5 gün içinde icra mahkemesine bildirmeniz gerekir.
Düzenleme tarihi: 20.12.2026
Muhatap adreste bulunamadığından tebligat 21/1 maddesi gereğince muhtara teslim edilmiş,
ihbarname kapısına yapıştırılmıştır.
Yapıştırma tarihi: 27.12.2026""",
    "3-odeme-emri-e-tebligat": """\
ÖDEME EMRİ
Genel haciz yoluyla takip
Dosya No: 2026/00003 Esas
Borca itirazınızı 7 gün içinde bildirebilirsiniz.
Düzenleme tarihi: 28.11.2026
e-Tebligat bilgileri
Elektronik adrese ulaşma tarihi: 01.12.2026
Okunma tarihi: 03.12.2026""",
    "4-mahkeme-karari": """\
T.C.
ESKİŞEHİR 3. ASLİYE HUKUK MAHKEMESİ
GEREKÇELİ KARAR
Esas No: 2026/00004
Karar tarihi: 30.06.2026
Kararın tebliğinden itibaren 2 hafta içinde istinaf yolu açık olmak üzere karar verildi.
Tebliğ tarihi: 13 Temmuz 2026""",
    "5-tebligat-tarihi-yok": """\
ESKİŞEHİR 9. İCRA DAİRESİ
ÖDEME EMRİ
Dosya No: 2026/00005 Esas
Borca itirazınızı 7 gün içinde bildirmeniz ihtar olunur.
Düzenleme tarihi: 02.12.2026""",
}


def _font(size: int) -> ImageFont.FreeTypeFont:
    path = next((f for f in FONTS if Path(f).exists()), None)
    if path is None:
        raise SystemExit("No TrueType font with Turkish letters found.")
    return ImageFont.truetype(path, size)


def render_page(text: str) -> Image.Image:
    """Render the text on an A4-like white page with the fictional-sample banner."""
    width, margin, size, gap = 1654, 110, 32, 54
    font, banner_font = _font(size), _font(36)
    lines: list[str] = []
    for raw in text.splitlines():  # wrap long lines to the page width
        words, current = raw.split(" "), ""
        for word in words:
            trial = f"{current} {word}".strip()
            if font.getlength(trial) > width - 2 * margin and current:
                lines.append(current)
                current = word
            else:
                current = trial
        lines.append(current)
    height = max(2339, 360 + gap * len(lines))
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, width, 110], fill=(190, 30, 30))
    draw.text((width // 2, 55), BANNER, fill="white", font=banner_font, anchor="mm")
    y = 220
    for ln in lines:
        draw.text((margin, y), ln, fill="black", font=font)
        y += gap
    draw.text((width // 2, height - 80), BANNER, fill=(190, 30, 30), font=banner_font, anchor="mm")
    return img


def as_phone_photo(page: Image.Image, angle: float = 2.0) -> Image.Image:
    """Make a page look like a phone photo: tilt, background, uneven light, noise."""
    import cv2

    arr = np.asarray(page, dtype=np.float32)
    h, w = arr.shape[:2]
    canvas = np.full((h + 240, w + 240, 3), 105, np.float32)
    canvas[120:120 + h, 120:120 + w] = arr
    m = cv2.getRotationMatrix2D((canvas.shape[1] / 2, canvas.shape[0] / 2), angle, 1)
    canvas = cv2.warpAffine(canvas, m, (canvas.shape[1], canvas.shape[0]), borderValue=(105, 105, 105))
    canvas *= np.linspace(1.0, 0.72, canvas.shape[1])[None, :, None]
    canvas = cv2.GaussianBlur(canvas, (0, 0), 0.9)
    canvas += np.random.default_rng(7).normal(0, 7, canvas.shape)
    out = Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8))
    return out.resize((out.width * 3 // 4, out.height * 3 // 4))


def write_pdf(text: str, path: Path) -> None:
    """Write a one-page PDF with a real text layer (no OCR needed to read it)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas

    font_path = next(f for f in FONTS if Path(f).exists())
    pdfmetrics.registerFont(TTFont("SampleFont", font_path))
    c = canvas.Canvas(str(path), pagesize=A4)
    w, h = A4
    c.setFillColorRGB(0.75, 0.12, 0.12)
    c.rect(0, h - 40, w, 40, fill=1, stroke=0)
    c.setFillColorRGB(1, 1, 1)
    c.setFont("SampleFont", 14)
    c.drawCentredString(w / 2, h - 26, BANNER)
    c.setFillColorRGB(0, 0, 0)
    c.setFont("SampleFont", 11)
    for i, ln in enumerate(text.splitlines()):
        c.drawString(50, h - 90 - 18 * i, ln)
    c.save()


def comparison_pdfs(out_dir: Path) -> None:
    """Use dates that expose a wrong classification instead of hiding it on a weekend."""
    for name, form, days in (("6-genel-haciz", 7, 7), ("7-senet", 10, 5), ("8-celiski", 7, 5)):
        text = (
            f"ÖDEME EMRİ\nÖrnek No: {form}\n\n"
            f"Borca itirazınızı {days} gün içinde bildirebilirsiniz.\n"
            "Düzenleme tarihi: 27.11.2026\n"
            "Tebliğ tarihi: 01.12.2026\nTeslim alan: Muhatabın kendisi (bizzat)"
        )
        write_pdf(text, out_dir / f"{name}.pdf")


def main(out_dir: Path) -> None:
    """Write PNG, phone-style JPEG and PDF versions of the samples."""
    out_dir.mkdir(parents=True, exist_ok=True)
    comparison_pdfs(out_dir)
    for name, text in SAMPLES.items():
        page = render_page(text)
        page.save(out_dir / f"{name}.png")
        if name.startswith(("1-", "2-")):
            photo = as_phone_photo(page, angle=2.0 if name.startswith("1-") else -2.5)
            buf = io.BytesIO()
            photo.save(buf, "JPEG", quality=80)
            (out_dir / f"{name}-telefon.jpg").write_bytes(buf.getvalue())
        if name.startswith("3-"):
            write_pdf(text, out_dir / f"{name}.pdf")
    print(f"Örnek belgeler yazıldı: {out_dir}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("docs/ornek-belgeler"))
