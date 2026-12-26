"""Generate one clean, fictional payment order for the live demo (PNG, phone photo, PDF).

With the default service date 25.12.2026 the last day is 04.01.2027 (25.12 + 7 days =
01.01.2027, New Year's Day, then a weekend), so the sample gives a date at the normal
address from 25.12.2026 to 02.01.2027. The layout is invented, not an official form.

Usage:
    python scripts/make_ideal_sample.py [--service-date 2026-12-25] [--out docs/ornek-belgeler]
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from make_sample_documents import BANNER, as_phone_photo

REGULAR = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf"]
BOLD = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"]
WIDTH, HEIGHT, MARGIN = 1654, 2339, 150
RED = (190, 30, 30)


def _font(paths: list[str], size: int) -> ImageFont.FreeTypeFont:
    path = next((p for p in paths if Path(p).exists()), None)
    if path is None:
        raise SystemExit("No TrueType font with Turkish letters found.")
    return ImageFont.truetype(path, size)


def render(service: date, issue: date) -> Image.Image:
    """Draw the fictional payment order on an A4 page (200 dpi)."""
    img = Image.new("RGB", (WIDTH, HEIGHT), "white")
    draw = ImageDraw.Draw(img)
    body, bold = _font(REGULAR, 32), _font(BOLD, 32)
    y = 0

    def centered(text: str, size: int, step: int) -> None:
        nonlocal y
        draw.text((WIDTH // 2, y), text, fill="black", font=_font(BOLD, size), anchor="ma")
        y += step

    def section(title: str) -> None:
        nonlocal y
        y += 34
        draw.text((MARGIN, y), title, fill="black", font=bold)
        draw.line([MARGIN, y + 56, WIDTH - MARGIN, y + 56], fill=(120, 120, 120), width=2)
        y += 82

    def row(label: str, value: str) -> None:
        nonlocal y
        draw.text((MARGIN, y), f"{label}:", fill="black", font=bold)
        draw.text((MARGIN + bold.getlength(f"{label}: "), y), value, fill="black", font=body)
        y += 58

    def paragraph(text: str) -> None:
        nonlocal y
        line = ""
        for word in text.split():
            trial = f"{line} {word}".strip()
            if body.getlength(trial) > WIDTH - 2 * MARGIN:
                draw.text((MARGIN, y), line, fill="black", font=body)
                y += 52
                line = word
            else:
                line = trial
        draw.text((MARGIN, y), line, fill="black", font=body)
        y += 74

    for top in (0, HEIGHT - 100):
        draw.rectangle([0, top, WIDTH, top + 100], fill=RED)
        draw.text((WIDTH // 2, top + 50), BANNER, fill="white", font=_font(BOLD, 36), anchor="mm")

    y = 180
    centered("T.C.", 34, 52)
    centered("ESKİŞEHİR 99. İCRA DAİRESİ", 38, 84)
    centered("ÖDEME EMRİ", 52, 78)
    centered("(Genel haciz yoluyla ilamsız takip)", 30, 60)

    section("TAKİP BİLGİLERİ")
    row("Dosya No", "2026/00000 Esas")
    row("Düzenleme tarihi", f"{issue:%d.%m.%Y}")
    row("Alacaklı", "Örnek Alacaklı A.Ş.")
    row("Borçlu", "Örnek Borçlu")
    row("Borç tutarı", "10.000,00 TL")

    section("BİLDİRİM")
    paragraph("Borcunuzu bu ödeme emrinin tebliğinden itibaren 7 gün içinde ödemeniz gerekir.")
    paragraph("Borca itirazınızı 7 gün içinde bildirebilirsiniz.")
    paragraph("İtiraz, takibi yapan icra dairesine yazılı veya sözlü olarak yapılır.")

    section("TEBLİĞ BİLGİLERİ")
    row("Tebliğ tarihi", f"{service:%d.%m.%Y}")
    row("Teslim alan", "Muhatabın kendisi")
    row("Tebliğ şekli", "Elden teslim")
    return img


def main() -> None:
    """Write the three versions of the sample."""
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--service-date", type=date.fromisoformat, default=date(2026, 12, 25))
    parser.add_argument("--out", type=Path, default=Path("docs/ornek-belgeler"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    page = render(args.service_date, args.service_date - timedelta(days=7))
    page.save(args.out / "0-ideal-ornek.png")
    page.save(args.out / "0-ideal-ornek.pdf", resolution=200)  # scanned-style PDF: uses OCR
    as_phone_photo(page, angle=1.5).save(args.out / "0-ideal-ornek-telefon.jpg", quality=85)
    print(f"Yazıldı: {args.out}")


if __name__ == "__main__":
    main()
