# Deadline rule engine (prototype)

[![tests](https://github.com/zeyekey/tasar-msurecleri/actions/workflows/tests.yml/badge.svg)](https://github.com/zeyekey/tasar-msurecleri/actions/workflows/tests.yml)

Part of the ESOGÜ Tasarım Süreçleri project *"Yapay Zekâ Destekli Hukuk ve Süreç Asistanı Botu"* (Section B, Group 1).

This module turns fields that were read from a legal document and **confirmed by the user** into a last day, or explains why it will not give one. It implements the rules from the analysis report (SG-SÜR-01..09, SG-UYR-01..07). It can also read an uploaded photo or PDF of the document with OCR and pre-fill the form (optional, see "Document upload (OCR)"); the user still checks and confirms every field. It does no language-model work.

## Demo Video

[![Watch the demo video](scripts/docs/assets/demo_thumbnail.png)](scripts/docs/assets/demo.mp4)

▶ Click the thumbnail to watch the 2-minute demo.

## Figma prototype

The interface design is a clickable Figma prototype: 6 screens, plus the "date missing" state of screen 5 and the reading-settings screen. Screens 4–6 are the mobile version of the working site.

- **Prototype (clickable):** [open in Figma](https://www.figma.com/proto/B9WtSkdXmAtLWKrTXCHfLi/GRUP_01-Tebligat-S%C3%BCre-Asistan%C4%B1-Prototip?node-id=1-844&p=f&scaling=min-zoom&content-scaling=fixed&page-id=0%3A1&starting-point-node-id=1%3A844)
- **Design file:** [open in Figma](https://www.figma.com/design/B9WtSkdXmAtLWKrTXCHfLi/GRUP_01-Tebligat-S%C3%BCre-Asistan%C4%B1-Prototip?node-id=0-1)
- Screen images and their HTML source: [`docs/figma/`](docs/figma/)

![Figma screens](docs/figma/png/figma_ekranlar_serit.png)

> All examples and test data are fictional. The output is informational and is not legal advice.

## Requirements

- Python 3.11 or newer (uses `enum.StrEnum`)
- `pytest` and `pytest-cov` only for the tests (`requirements.txt`)
- No other dependencies for the calculator: the database is SQLite from the standard library
- Optional, for document upload: the packages in `requirements-ocr.txt` and the Tesseract program with Turkish (see "Document upload (OCR)")

GitHub Actions runs the tests on Python 3.11, 3.12 and 3.13 for every push (`.github/workflows/tests.yml`). To run the OCR tests there too, replace that file with `tests.yml.proposed` (it also installs Tesseract with Turkish); without it the OCR tests are skipped in CI.

## Quick start

```bash
cd tasar-msurecleri
python -m pip install -r requirements.txt
python -m pytest -v                               # 110 tests (OCR tests are skipped without Tesseract)

# Web interface (recommended for the demo)
python -m deadline_engine serve                   # then open http://127.0.0.1:8000 (add ?demo for presenter tools)

# Command line
python -m deadline_engine init-db demo.db
python -m deadline_engine calc --db demo.db \
    --doc-type CIVIL_JUDGMENT --method STANDARD \
    --event-date 2026-07-13 --confirmed --today 2026-07-14 --ics son-gun.ics
```

Exit code: `0` if a date was shown, `1` if not (needs input, new image or referral).

## Web interface

`python -m deadline_engine serve [--port 8000] [--db FILE]` starts a local server built on Python's standard library; no extra packages are needed. It listens on `127.0.0.1` only, so it is reachable from the same computer only. Stop it with Ctrl+C.

By default the database is kept **in memory**, loaded from `db/schema_sqlite.sql` and `db/seed.sql` at start-up, so nothing is written to disk. This also avoids Windows "Controlled folder access" blocking Python from creating a file in the project folder. Use `--db` only if you need a database file.

The layout follows a public-service page: header with two links, breadcrumb, a title card, and the service in one panel with a numbered stepper. Every page says that this is a student project and not an official service. It is an original design and uses no official logos, emblems or service names.

| Page | Path | Content |
|---|---|---|
| Deadline calculator | `/` | Three steps, below |
| Legal aid | `/adli-yardim` | Office location, address, phone, e-mail (from the database), how to apply, required documents |

The calculator has three steps:

1. **Reading preference** (FOG-02), kept deliberately simple. An optional age range suggests a text size (18–39 → normal, 40–59 → large, 60+ → very large); the user can always pick the size directly and switch on high contrast. Read-aloud voice and speed are folded under "Sesli okuma ayarı". The age range is not sent to the server or stored; only size, contrast and voice are kept in the browser. "Aa Okuma ayarı" in the header reopens this step on any page.
2. **Document fields** (FG-07). Document type, how it arrived, and the date. The date question changes with the method (delivery / arrival at e-address / door affixing). Extra dates (the issue date, never used as the start (SG-UYR-02), and the e-Tebligat read date) and special situations are folded under "Belgede başka tarih var mı?". Calculation needs the confirmation tick.
3. **Result**. A status band ("Son gün hesaplandı"), the last day in large type with a countdown, then a table with both end times (office / UYAP), where to file, the service date and method, and the legal basis with rule version (FG-10), followed by adjustment notes, the SG-UYR-03 warning, "Takvime ekle (.ics)" (FG-11), "Sesli oku" (FG-13) and the reason codes (FOG-06). The urgency colour of the date and the status band always comes with a text label: green "Zamanınız var" (7 days or more), yellow "Süre yaklaşıyor" (3–6 days), red "Süre çok az" (2 days or fewer; with fewer than 2 days the engine refers instead, SG-UYR-05). If no date can be given, the band turns red or amber, the page explains why and links to the legal aid page (FG-12).

**Read-aloud voice.** The browser's own voices are used, so the text never leaves the computer. The page picks the most natural Turkish voice available (names containing "Natural" first, then "Online", then "Google"), and the user can choose another voice and the speed. Dates are read as words ("22 Aralık 2026"), not digit by digit. Voice quality depends on the browser: **Microsoft Edge on Windows** offers natural Turkish voices and is recommended for the demo; Chrome offers "Google Türkçe"; Firefox uses the operating system's voices.

**Example case.** "Örnek sonucu göster" (step 1) and "Kurgusal bir örnekle deneyin" (step 2) fill in a fictional general payment order delivered the day **before "today"** and show the result. Because the date is relative to "today", the example always gives a working result.

**Presenter tools.** Open `http://127.0.0.1:8000/?demo` to show a panel where you can set the date used as "today" and fill the form with the fictional test scenarios (T-01, T-03, T-05, T-07, T-21, T-26, T-30). Scenarios with an issue or read date open "Belgede başka tarih var mı?" so the date is visible. The confirmation tick is left for the presenter. The panel is hidden at the normal address.

**Usability test.** `http://127.0.0.1:8000/?today=2026-12-08` fixes the date used as "today" without showing the presenter panel, so the fictional test documents give the same result on any day (see `docs/kullanilabilirlik-testi`). `?today` and `?demo` are kept when moving between the two pages.

API, used by the page and by `tests/test_web.py`:

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/`, `/adli-yardim` | – | The pages |
| GET | `/static/style.css`, `/static/app.js` | – | Shared style and script (only these two files are served) |
| GET | `/api/legal-aid` | – | Legal aid office as JSON |
| POST | `/api/calculate` | JSON fields of `CaseInput` + optional `today` | Result as JSON |
| POST | `/api/ics` | Same | `.ics` file, or 409 if no date was shown |

## Document upload (OCR)

On step 2 the page offers "Belgenizi yükleyin" when OCR is available on the server (`GET /api/ocr-status`). The user ticks the consent box (FG-14), then takes a photo or picks a JPEG, PNG, WEBP, TIFF or PDF file (max. 10 MB).

How it works (`deadline_engine/ocr.py`):

1. **PDF with a text layer** (e.g. downloaded from e-Devlet/UYAP): the text is taken directly, no OCR.
2. **Photo or scanned PDF**: Tesseract (`tur`) reads the raw image. If the reading is incomplete or its mean word confidence is below 88, the page is cut out of the photo, straightened, cleaned (screen patterns, uneven light) and read again; sideways and upside-down photos are turned (FG-02). A date that two readings disagree on, or that was seen only once in a weaker reading, is shown as "Emin olamadık, lütfen kontrol edin".
3. **Field rules**: the document type comes from the title (`ÖDEME EMRİ`, `KAMBİYO`, `HUKUK MAHKEMESİ` + `GEREKÇELİ KARAR`, out-of-scope courts) (FG-16); the method of service from cues such as `e-Tebligat`, `21/1`, `kapısına yapıştır`, `Tebliğ tarihi`; each date is classified **only by the label on its own line** (düzenleme / okunma / yapıştırma / elektronik adrese ulaşma / tebliğ tarihi). The event date is picked to match the method (SG-SÜR-07, -08). The issue date is kept separate and never used as the start (SG-UYR-02). Dates without a label are listed but never assigned (SG-UYR-01).
4. **The page pre-fills the form** and shows, under each field, the line it came from ("Belgeden okundu: …"), or "Emin olamadık, lütfen kontrol edin" when cues conflict. The objection/appeal period sentence is quoted. The confirmation box stays **unticked**: nothing is calculated until the user checks and confirms (FG-07). If the photo is unclear, the page asks for a new photo or manual entry (FG-03, SG-UYR-07).

Privacy (FOG-07): the file is read in memory and discarded; nothing is written to disk or logged, and the response contains only the field suggestions, not the document text.

**Install OCR on Windows:**

1. Install Tesseract from https://github.com/UB-Mannheim/tesseract/wiki and tick **Turkish** under "Additional language data" during setup (default folder `C:\Program Files\Tesseract-OCR`, found automatically; otherwise set `TESSERACT_CMD`).
2. `python -m pip install -r requirements-ocr.txt`
3. `python -m deadline_engine serve` should print `Belge okuma (OCR): açık`.

Without these the site works as before and simply hides the upload box.

**Fictional sample documents** for the demo and the usability test are in `docs/ornek-belgeler/` (PNG, phone-style JPEG, a PDF with a text layer, and one without a service date). Every file carries a red "KURGUSAL ÖRNEK – GERÇEK BELGE DEĞİLDİR" banner. Regenerate them with `python scripts/make_sample_documents.py`.

**Limits:** tested on clean and simulated phone photos of the fictional samples, not on real documents. Real forms (stamps, handwriting, folded paper, perspective) will be harder; measure this in the usability test with a few real, anonymised documents.

## Online

The same server can run on a hosting service so that anyone can open it from a phone, without Python. The repository contains a `Dockerfile` (Python 3.12 + Tesseract with Turkish + OCR packages) and a `render.yaml` blueprint for [Render](https://render.com)'s free plan.

1. Create a Render account (free) and sign in with GitHub.
2. **New + → Blueprint**, pick this repository, confirm. Render builds the Docker image and gives an address such as `https://tebligat-sure-asistani.onrender.com`.
3. Every push to the main branch redeploys automatically.

Notes:

- The repository is private and belongs to `zeyekey`, so Render must be connected **from that GitHub account** (or the repository made public).
- On the free plan the service sleeps after about 15 minutes without visitors; the first visit after that takes about a minute. Open the page a few minutes before the presentation.
- Online, `--host 0.0.0.0` and `$PORT` are used (see the Dockerfile). Locally the default stays `127.0.0.1`.
- Protections in place: uploads need consent, max. 10 MB, file type checked by signature, 20 uploads per 10 minutes per visitor, at most 2 OCR jobs at a time, security headers (Content-Security-Policy, no framing, no referrer), no logging of request bodies.
- Online, uploaded documents leave the user's phone and are processed on the host's server (in memory, not stored). The consent text on the page says so. Use the fictional samples in demos; tell test users not to upload documents with real personal data unless they accept this.

Any Docker host works the same way (e.g. Hugging Face Spaces with `PORT=7860`).

## Command-line options (`calc`)

| Option | Values |
|---|---|
| `--doc-type` | `GENERAL_PAYMENT_ORDER` (genel haciz, 7 days), `BILL_PAYMENT_ORDER` (kambiyo, 5 days), `CIVIL_JUDGMENT` (istinaf, 2 weeks), `OUT_OF_SCOPE`, `UNKNOWN` |
| `--method` | `STANDARD`, `ELECTRONIC` (arrival at e-address), `DOOR_AFFIX` (TK m. 21/1), `UNKNOWN` |
| `--event-date` | ISO date of the starting event; omit it if the document has none |
| `--issue-date` | Issue date (shown only, never used as the start) |
| `--read-date` | e-Tebligat read date (no effect on the result) |
| `--confirmed` | The user confirmed type, method and date |
| `--today` | "Today" as an ISO date, so the demo is reproducible |
| `--ics` | Write a calendar reminder to this path |

## Layout

```text
tasar-msurecleri/
├── deadline_engine/
│   ├── models.py        # enums and dataclasses
│   ├── repository.py    # SQLite access, init_db()
│   ├── calendar.py      # working days, judicial recess
│   ├── engine.py        # calculation (Figure 9 of the analysis report)
│   ├── checks.py        # pre-checks, one class per check (Chain of Responsibility)
│   ├── notification.py  # date of service per method of service (Strategy)
│   ├── ics.py           # .ics reminder
│   ├── cli.py           # command-line demo
│   ├── ocr.py           # reading uploaded photos/PDFs, field suggestions
│   ├── web.py           # web server and JSON API
│   └── static/          # web site, no external files or CDNs
│       ├── index.html       # deadline calculator
│       ├── adli-yardim.html # legal aid page
│       ├── style.css        # shared layout, text sizes, high contrast, urgency colours
│       └── app.js           # shared script
├── db/
│   ├── schema_sqlite.sql    # runnable schema, triggers and constraints
│   ├── seed.sql             # rules, 2026–2027 holidays, warning text
│   └── schema_postgres.sql  # design of the real system (report 4.2)
├── tests/                   # 110 unit, database, web and OCR tests
├── docs/
│   ├── test-cases.md            # test tables for report 4.5 and 5.3
│   ├── test-run.txt             # last pytest run with coverage
│   ├── diagrams/                # PlantUML sources and PNGs (class, sequence, state, E/R)
│   ├── screenshots/             # web interface screenshots used in the report
│   ├── ornek-belgeler/          # fictional sample documents for the upload demo
│   └── kullanilabilirlik-testi/ # usability test protocol (.docx) and record form (.xlsx)
├── scripts/make_sample_documents.py  # generates docs/ornek-belgeler
├── scripts/docs/            # scripts that generate the documents below (see "Regenerating the documents")
├── teslim/                  # design and implementation report (.docx) and presentation (.pptx)
├── requirements-ocr.txt     # optional OCR packages
├── Dockerfile, render.yaml  # running the site online
```

## Regenerating the documents

The report, presentation, usability documents and screenshots are generated from the code and the database, so counts and rule tables stay in step with the implementation. Run from the repository root; each output path is optional and defaults to the file in the tree above.

```bash
python -m pip install python-docx python-pptx openpyxl pillow playwright pymupdf
python -m playwright install chromium

python scripts/docs/shots.py            # docs/screenshots/*.png (starts its own server)
python scripts/docs/build_report.py     # teslim/GRUP_01_TASARIM_UYGULAMA_RAPORU.docx
python scripts/docs/build_deck.py       # teslim/GRUP_01_TASARIM_UYGULAMA_SUNUM.pptx
python scripts/docs/build_protocol.py   # docs/kullanilabilirlik-testi/Kullanilabilirlik_Testi_Protokolu.docx
python scripts/docs/build_xlsx.py       # docs/kullanilabilirlik-testi/Kullanilabilirlik_Testi_Kayit.xlsx
```

- Regenerating **overwrites** the files, including anything the team typed into them. Fill in the "EKİP EKLEYECEK" placeholders only after the last regeneration, or edit the scripts instead.
- `scripts/docs/assets/` holds the ESOGÜ logo and the analysis presentation, whose slide master the new presentation reuses.
- Diagrams: `docs/diagrams/*.puml` are rendered with PlantUML (`java -jar plantuml.jar -tpng docs/diagrams/*.puml`); the jar is not in the repository.
- Windows with Microsoft Office only: `scripts/docs/render.ps1 -In FILE -OutDir DIR [-SaveToc]` converts a .docx or .pptx to PDF and page images for checking; `-SaveToc` also writes the refreshed table of contents into the report. `scripts/docs/grid.py DIR COLS` tiles the page images into contact sheets. Open the .xlsx once in Excel and save it so the summary sheet's formulas have values.
- The presentation uses the DM Sans and Inter fonts; install them on the presenting computer, otherwise PowerPoint substitutes another font.

## How a calculation runs

1. **Pre-checks, no date if any fails:** unreadable field → new image (SG-UYR-07); unknown type (FG-16) or out-of-scope type (SG-UYR-06) → refer; strategy question or suspected irregular service → refer (SG-UYR-05); unknown method → refer; missing date → ask (SG-UYR-01; the issue date is never used, SG-UYR-02); future or suspicious year → ask (FG-06); not confirmed → ask (FG-07).
2. **Service date:** electronic = arrival + 5 days (SG-SÜR-07); door affixing = affixing date (SG-SÜR-08); otherwise the delivery date.
3. **Rule** valid on the service date is loaded from the published rule set.
4. **Last day** = service date + period. The service day is not counted, and holidays inside the period are counted (SG-SÜR-03).
5. **Judicial recess** for civil judgments only: if the period ends between 20.07 and 31.08 → 07.09 (SG-SÜR-06). Not for enforcement (SG-SÜR-04).
6. **Roll** to the first working day if the last day is a Saturday, Sunday or full holiday.
7. **Safety checks:** holiday calendar checked for every year involved (SG-SÜR-01); not expired and at least 2 days left (SG-UYR-05).
8. **Result:** last day with both end times (office hours / UYAP 23.59), basis, rule version, SG-UYR-03 warning and legal aid office.

## Open questions for the expert review

These are coded conservatively and must be confirmed by a lawyer before the demo:

1. **Half-day holidays** (arife, 28 October): the engine does **not** extend a deadline that ends on one; it flags it instead.
2. **Saturday** is treated as a non-working day for rolling the last day forward.
3. **"Very little time left"** (SG-UYR-05) is set to fewer than 2 days (`DEFAULT_MIN_DAYS_LEFT` in `engine.py`). This is a team decision.
4. **Where to file an istinaf appeal**: now the court that gave the judgment (HMK m. 343). Have a lawyer confirm the wording.
5. **Religious holiday dates for 2026–2027** come from press reports of the Diyanet calendar. Check them against the official calendar.
6. **Legal aid contact details and document list** were taken from the Eskişehir Barosu website on 16.12.2026. Phone, e-mail and address are the bar's general contacts; the site gives no office-specific ones. Re-check before the presentation.

## Changing rules

Published rules cannot be edited or deleted; database triggers enforce this. To change a rule, close the old one by setting `valid_to`, then add a new rule set version. Validity periods for the same document type cannot overlap. See tests T-50..T-53.
