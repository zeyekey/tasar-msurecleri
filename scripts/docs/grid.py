"""Tile page images into contact sheets: grid.py DIR COLS [PER_SHEET]."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

d = Path(sys.argv[1])
cols = int(sys.argv[2])
per = int(sys.argv[3]) if len(sys.argv) > 3 else cols * 2
pages = sorted(d.glob("page-*.png"))
for s in range(0, len(pages), per):
    chunk = pages[s:s + per]
    ims = [Image.open(p).convert("RGB") for p in chunk]
    w, h = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (w + 10) + 10, rows * (h + 10) + 10), "#888888")
    for i, im in enumerate(ims):
        x, y = 10 + (i % cols) * (w + 10), 10 + (i // cols) * (h + 10)
        sheet.paste(im.resize((w, h)), (x, y))
        ImageDraw.Draw(sheet).text((x + 4, y + 4), chunk[i].stem, fill="red")
    out = d / f"sheet-{s // per + 1}.png"
    sheet.save(out)
    print(out)
