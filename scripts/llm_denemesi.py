"""Run the configured language model on the fictional samples and save every raw result.

Usage (project folder, after setting LLM_BASE_URL, LLM_MODEL and LLM_API_KEY):
    python scripts/llm_denemesi.py --repeat 3 --out runs/2026-12-30-llm

Writes ``config.json`` and ``sonuclar.csv``. The last two CSV columns are filled in by a
person who compares the explanation with the document; the script does not judge meaning.
"""

from __future__ import annotations

import argparse
import csv
import json
import platform
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from deadline_engine import llm, ocr  # noqa: E402

SAMPLES = ["0-ideal-ornek.png", "1-odeme-emri-elden.png", "2-kambiyo-kapiya-yapistirma.png",
           "3-odeme-emri-e-tebligat.pdf", "4-mahkeme-karari.png", "5-tebligat-tarihi-yok.png",
           "6-genel-haciz.pdf", "7-senet.pdf"]


def main() -> int:
    """Run the trial and return a process exit code."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    config = llm.load_config()
    if config is None:
        print("LLM_BASE_URL ve LLM_MODEL tanımlı değil.", file=sys.stderr)
        return 2
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "config.json").write_text(json.dumps({
        "started": datetime.now().astimezone().isoformat(timespec="seconds"),
        "base_url": config.base_url, "model": config.model, "effort": config.effort,
        "temperature": 0,
        "repeat": args.repeat, "samples": SAMPLES, "prompt": llm.SYSTEM_PROMPT,
        "python": platform.python_version(), "system": platform.platform(),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    counts: dict[str, int] = {}
    with (args.out / "sonuclar.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, delimiter=";")
        writer.writerow(["belge", "tekrar", "durum", "neden", "sure_sn", "aciklama", "kaynak_cumle",
                         "anlam_dogru_mu", "degerlendiren"])
        for name in SAMPLES:
            lines = ocr.read_document((ROOT / "docs" / "ornek-belgeler" / name).read_bytes()).lines
            for turn in range(1, args.repeat + 1):
                start = time.perf_counter()
                r = llm.explain(lines, config)
                seconds = time.perf_counter() - start
                counts[r.status] = counts.get(r.status, 0) + 1
                writer.writerow([name, turn, r.status, r.reason, f"{seconds:.1f}".replace(".", ","),
                                 r.explanation, r.source_sentence, "", ""])
                print(f"{name} #{turn}: {r.status} {r.reason} {seconds:.1f} sn")
    print(counts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
