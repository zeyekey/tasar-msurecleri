# Deadline rule engine (prototype)

[![tests](https://github.com/zeyekey/tasar-msurecleri/actions/workflows/tests.yml/badge.svg)](https://github.com/zeyekey/tasar-msurecleri/actions/workflows/tests.yml)

Part of the ESOGÜ Tasarım Süreçleri project *"Yapay Zekâ Destekli Hukuk ve Süreç Asistanı Botu"* (Section B, Group 1).

This module turns fields that were read from a legal document and **confirmed by the user** into a last day, or explains why it will not give one. It implements the rules from the analysis report (SG-SÜR-01..09, SG-UYR-01..07). It can also read an uploaded photo or PDF of the document with OCR and pre-fill the form (optional, see "Document upload (OCR)"); the user still checks and confirms every field. An optional language model can explain an uploaded document in plain words; it takes no part in the calculation.

## Ekip için hızlı kontrol · 29 Aralık 2026

- [Yapay zekânın kapsamı ve mevzuat ön incelemesi](docs/uygulama-incelemesi.md) içinde hazır görüşme soruları ve fotoğraf okuma provası var.
- [Beş teknik senaryo](docs/senaryo-sonuclari.txt) için `python -m unittest discover -s tests -p test_scenarios.py -v` çalıştırın.
- [Ek avukat yanıtı](docs/uzman-gorusu/Uzman_Gorusu_Kaydi.docx): istinaf yeri, cumartesi ve yarım gün. Kurallara işlendi (T-124–T-130).

- [Tam test kaydı](docs/test-run.txt): 171/171 geçti (30.12.2026, Linux, Türkçe Tesseract dahil, kapsam %86). Kendi bilgisayarınızda da çalıştırın.
- Fotoğraf okuma için Türkçe Tesseract gerekiyor. Yalnızca metin içeren PDF denemesi için `python -m pip install "pdfplumber>=0.10"` yeterli. Elle giriş için ek paket gerekmez.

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

The workflow in `.github/workflows/tests.yml` is configured for Python 3.11, 3.12 and 3.13. The 3.12 job installs Tesseract, explicitly checks for Turkish support and runs the OCR tests. Check the actual run before reporting the results.

## Quick start

```bash
# Run in the folder containing deadline_engine/ and requirements.txt
python -m pip install -r requirements.txt
python -m pytest -v -rs                          # inspect skips, especially for OCR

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
2. **Document fields** (FG-07). Document type, how it arrived, and the date. The date question changes with the method (delivery / arrival at e-address / door affixing). The issue date is asked right above it and is never used as the start (SG-UYR-02): service before the issue date gives no date, and service on the same day must be confirmed once more. The e-Tebligat read date and special situations are folded under "Belgede başka tarih var mı?". Calculation needs the confirmation tick.
3. **Result**. A status band ("Son gün hesaplandı"), the last day in large type with a countdown, then a table with both end times (office / UYAP), where to file, the service date and method, and the legal basis with rule version (FG-10), followed by adjustment notes, the SG-UYR-03 warning, "Takvime ekle (.ics)" (FG-11), "Sesli oku" (FG-13) and the reason codes (FOG-06). The urgency colour of the date and the status band always comes with a text label: green "Zamanınız var" (7 days or more), yellow "Süre yaklaşıyor" (3–6 days), red "Süre çok az" (2 days or fewer; with fewer than 2 days an urgent notice above the date also refers the user to a lawyer or the legal aid office, SG-UYR-05). If no date can be given, the band turns red or amber, the page explains why and links to the legal aid page (FG-12).

**Read-aloud voice.** The available Turkish voices depend on the browser and operating system. Some voices use online services that may receive the text. Use fictional examples. The settings allow changing the voice and speed. Dates are read as words.

**Example case.** "Örnek sonucu göster" (step 1) and "Kurgusal bir örnekle deneyin" (step 2) fill in a fictional general payment order delivered the day **before "today"** and show the result. Because the date is relative to "today", the example always gives a working result.

**Presenter tools.** Open `http://127.0.0.1:8000/?demo` to show a panel where you can set the date used as "today" and fill the form with the fictional test scenarios (T-01, T-03, T-05, T-07, T-21, T-26, T-30). Scenarios with a read date open "Belgede başka tarih var mı?" so the date is visible. The confirmation tick is left for the presenter. The panel is hidden at the normal address.

**Usability test.** `http://127.0.0.1:8000/?today=2026-12-08` fixes the date used as "today" without showing the presenter panel, so the fictional test documents give the same result on any day (see `docs/kullanilabilirlik-testi/`). `?today` and `?demo` are kept when moving between the two pages. The test was run with 5 participants on 29–30 December 2026 and was not passed; see report section 5.3 for the results and for differences between the record and the version of that time.

API, used by the page and by `tests/test_web.py`:

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/`, `/adli-yardim` | – | The pages |
| GET | `/static/style.css`, `/static/app.js` | – | Shared style and script (only these two files are served) |
| GET | `/api/legal-aid` | – | Legal aid office as JSON |
| GET | `/api/ocr-status` | – | Photo OCR, text-PDF and language-model availability |
| POST | `/api/extract?consent=1` | Raw file bytes | Field suggestions, source lines and consistency flags; with `&ai=1` also the explanation |
| POST | `/api/calculate` | JSON fields of `CaseInput` + optional `today` | Result as JSON |
| POST | `/api/ics` | Same | `.ics` file, or 409 if no date was shown |

## Document upload (OCR)

At step 2, `GET /api/ocr-status` reports separate `available` (photo OCR) and `pdf_text` flags. A user can consent for one upload at a time (FG-14). JPEG, PNG, WEBP, TIFF and scanned PDFs need OCR. A text PDF needs only `pdfplumber`. The limit is 10 MB. Only the first three PDF pages are read.

How it works (`deadline_engine/ocr.py`):

1. **PDF with a text layer** (e.g. downloaded from e-Devlet/UYAP): the text is taken directly, no OCR.
2. **Photo or scanned PDF**: Tesseract (`tur`) reads the raw image. If the reading is incomplete or its mean word confidence is below 88, the page is cut out of the photo, straightened, cleaned (screen patterns, uneven light) and read again; sideways and upside-down photos are turned (FG-02). A date that two readings disagree on, or that was seen only once in a weaker reading, is shown as "Emin olamadık, lütfen kontrol edin".
3. **Field rules**: the document type comes from the title (`ÖDEME EMRİ`, `KAMBİYO`, `HUKUK MAHKEMESİ` + `GEREKÇELİ KARAR`, out-of-scope courts) (FG-16); the method of service from cues such as `e-Tebligat`, `21/1`, `kapısına yapıştır`, `Tebliğ tarihi`; each date is classified **only by the label on its own line** (düzenleme / okunma / yapıştırma / elektronik adrese ulaşma / tebliğ tarihi). The event date is picked to match the method (SG-SÜR-07, -08). The issue date is kept separate and never used as the start (SG-UYR-02). Dates without a label are listed but never assigned (SG-UYR-01).
4. **The page pre-fills the form** and shows, under each field, the line it came from ("Belgeden okundu: …"), or "Emin olamadık, lütfen kontrol edin" when cues conflict. The objection/appeal period sentence is quoted. The confirmation box stays **unticked**: nothing is calculated until the user checks and confirms (FG-07). If the photo is unclear, the page asks for a new photo or manual entry (FG-03, SG-UYR-07).

Privacy (FOG-07) — The app sends the upload to the running server, processes it in memory and does not retain it or log the body. Field suggestions include supporting lines. Use fictional documents only. Local processing requires the server to be on the same device.

**Consistency checks.** Carry `document_period_days` and `extraction_issue` from the extraction response into calculation and calendar requests. A conflicting form or objection period blocks both outputs. Changing the way the document was served clears the previous event date. Editing input invalidates confirmation. Uploading a new document clears prior suggestions, even on failure.

**Install OCR on Windows:**

1. Install Tesseract from https://github.com/UB-Mannheim/tesseract/wiki and tick **Turkish** under "Additional language data" during setup (default folder `C:\Program Files\Tesseract-OCR`, found automatically; otherwise set `TESSERACT_CMD`).
2. `python -m pip install -r requirements-ocr.txt`
3. `python -m deadline_engine serve` should print `Belge okuma (OCR): açık`.

When Tesseract is missing, `python -m pip install "pdfplumber>=0.10"` enables text PDFs. If neither reader is available the site hides the upload box and keeps manual input available.

**Fictional sample documents** for the demo and the usability test are in `docs/ornek-belgeler/` (PNG, phone-style JPEG, a PDF with a text layer, and one without a service date). Every file carries a red "KURGUSAL ÖRNEK – GERÇEK BELGE DEĞİLDİR" banner. Regenerate them with `python scripts/make_sample_documents.py`.

**Limits.** Simulated photos do not establish performance on real documents. Test different angles and lighting on printed fictional samples before the demo.

## Plain-language explanation (language model, optional)

If the user ticks a second consent box when uploading, a highlighted box "Belge ne diyor?" on the result page explains the document in at most three sentences and quotes the line it relies on (`deadline_engine/llm.py`, FG-05). The model **never sees or returns a date, fills in the form or takes part in the calculation** (SG-SÜR-01). It does not run for manual entry.

- Only the lines that name the document and its period are sent; dates, amounts, file numbers, phone numbers, IBANs and e-mail addresses in them are masked (FOG-07). A person's name inside a selected sentence is **not** masked, so use fictional documents only.
- An answer is discarded if it contains a date, a period that is not in the document, an invented quote or advice (SG-UYR-04). Contradictory or unreadable documents are not sent.
- If the service is off, slow or fails, reading and calculating work as before.

The feature is off unless both `LLM_BASE_URL` and `LLM_MODEL` are set. `LLM_API_KEY` is needed for online services; never write it to a file. `LLM_EFFORT` (`minimal`, `low`, `medium`, `high`, `xhigh`; optional) sets how long the model may think: more effort is slower, and an answer that takes over 12 s is dropped. On Windows the launcher asks for the key at a hidden prompt:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start_with_llm.ps1          # Gemini API, gemini-helium, effort low
powershell -ExecutionPolicy Bypass -File scripts\start_with_llm.ps1 -Local   # Ollama; first: ollama pull qwen2.5:7b
powershell -ExecutionPolicy Bypass -File scripts\start_with_llm.ps1 -Trial   # 8 samples x 3 repeats -> runs/<time>-llm/
```

Add `-Effort medium` or `-Model gemini-3.1-flash-lite` to change the defaults. The console prints the outcome of each request, e.g. `ok`, `rejected DATE` or `error HTTP_429` (quota). On other systems set the variables with `export` and run `python -m deadline_engine serve` or `python scripts/llm_denemesi.py --repeat 3 --out runs/<name>`. According to Google's [pricing page](https://ai.google.dev/gemini-api/docs/pricing), free-tier content may be used to improve its products. Do not set these variables on the public Render deployment.

**Status.** The safeguards are tested with a stand-in local server (T-138–T-149). The meaning and speed of a real model's answers have not been measured yet; two people must rate the trial's `sonuclar.csv` first.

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
| `--issue-date` | Issue date (never the start; compared with the service date) |
| `--same-day-confirmed` | The user confirmed service on the issue date |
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
│   ├── llm.py           # optional plain-language explanation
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
├── tests/                   # unit, database, web, OCR and regression tests
├── docs/
│   ├── test-cases.md            # test tables for report 4.5 and 5.3
│   ├── test-run.txt             # full recorded run (171 passed, 86% coverage)
│   ├── verification-run.txt     # earlier Windows run of T-104 through T-123
│   ├── diagrams/                # PlantUML sources and PNGs (class, sequence, state, E/R)
│   ├── screenshots/             # web interface screenshots used in the report
│   ├── ornek-belgeler/          # fictional sample documents for the upload demo
│   └── kullanilabilirlik-testi/ # usability test protocol (.docx) and record form (.xlsx)
├── scripts/make_sample_documents.py  # generates docs/ornek-belgeler
├── scripts/docs/            # scripts that generate the documents below (see "Regenerating the documents")
├── teslim/                  # final report (.pdf), presentation (.pptx), planning and analysis files
├── requirements-ocr.txt     # optional OCR packages
├── Dockerfile, render.yaml  # running the site online
```

## Regenerating the documents

Run the document scripts from the repository root. The report and presentation use saved evidence, screenshots and manually reviewed text. Review them again when changing data or rules.

```bash
python -m pip install python-docx python-pptx openpyxl pillow playwright pymupdf
python -m playwright install chromium

python scripts/docs/shots.py            # docs/screenshots/*.png (starts its own server)
python scripts/docs/build_report.py     # teslim/GRUP_01_TASARIM_UYGULAMA_RAPORU.docx
python scripts/docs/build_deck.py       # teslim/GRUP_01_TASARIM_UYGULAMA_SUNUM.pptx
python scripts/docs/build_protocol.py   # docs/kullanilabilirlik-testi/Kullanilabilirlik_Testi_Protokolu.docx
```

- Back up manual edits before rebuilding Word or PowerPoint files. These scripts replace their output. Update screenshots first when the UI changes.
- The scripts regenerate the design and implementation report and deck as they stood before the usability results were added. The submitted versions are `teslim/GRUP_01_FINAL_RAPOR.pdf` and `teslim/GRUP_01_FINAL_SUNUM.pptx`.
- `scripts/docs/assets/` holds the ESOGÜ logo and the analysis presentation, whose slide master the new presentation reuses.
- Diagrams: `docs/diagrams/*.puml` are rendered with PlantUML (`java -jar plantuml.jar -tpng docs/diagrams/*.puml`); the jar is not in the repository.
- Windows with Microsoft Office only: `scripts/docs/render.ps1 -In FILE -OutDir DIR [-SaveToc]` converts a .docx or .pptx to PDF and page images for checking; `-SaveToc` also writes the refreshed table of contents into the report. `scripts/docs/grid.py DIR COLS` tiles the page images into contact sheets. Open the .xlsx once in Excel and save it so the summary sheet's formulas have values.
- The presentation uses the DM Sans and Inter fonts; install them on the presenting computer, otherwise PowerPoint substitutes another font.

## How a calculation runs

1. **Pre-checks, no date if any fails:** unreadable field → new image (SG-UYR-07); unknown type (FG-16) or out-of-scope type (SG-UYR-06) → refer; strategy question or suspected irregular service → refer (SG-UYR-05); unknown method → refer; missing date → ask (SG-UYR-01; the issue date is never used, SG-UYR-02); future or suspicious year → ask (FG-06); service before or on the issue date → ask (SG-UYR-02); not confirmed → ask (FG-07).
2. **Service date:** electronic = arrival + 5 days (SG-SÜR-07); door affixing = affixing date (SG-SÜR-08); otherwise the delivery date.
3. **Rule** valid on the service date is loaded from the published rule set. If the extracted objection or appeal period conflicts with it, the engine declines to calculate.
4. **Last day** = service date + period. The service day is not counted, and holidays inside the period are counted (SG-SÜR-03).
5. **Judicial recess** for civil judgments only: if the period ends between 20.07 and 31.08 → 07.09 (SG-SÜR-06). Not for enforcement (SG-SÜR-04).
6. **Roll** to the first working day if the last day is a Saturday, Sunday or full holiday.
7. **Safety checks:** holiday calendar checked for every year involved (SG-SÜR-01); an expired period gets no date; with fewer than 2 days left the date is shown with an urgent notice (SG-UYR-05).
8. **Result:** last day with both end times (office hours / UYAP 23.59), basis, rule version, SG-UYR-03 warning and legal aid office.

## Expert review

A lawyer answered three questions in writing ([record](docs/uzman-gorusu/Uzman_Gorusu_Kaydi.docx)):

1. **Half-day holidays** (arife, 28 October) do **not** extend a deadline. Offices accept filings until 13.00, UYAP until 23.59. Practice is not uniform; the engine follows the safer view.
2. **Saturday** is a non-working day; the last day moves to the next working day for offices and UYAP.
3. **Istinaf** petitions go to the court that issued the judgment or to a court elsewhere (HMK art. 343). The registration date counts, and fees are due (art. 344).

Still open: **"very little time left"** (SG-UYR-05) is fewer than 2 days (`DEFAULT_MIN_DAYS_LEFT` in `engine.py`). This is a team decision. Since 30 December 2026 the date is shown with an urgent notice in this case; before that no date was shown. Lawyer A1 had advised referral without a date, so this change needs expert confirmation. The analysis report also asks for a senior expert to review the whole rule table.

## Reference data checked on 29 December 2026

- The 2026 and 2027 holiday entries were compared with the [2026](https://vakithesaplama.diyanet.gov.tr/icerik.php?icerik=158) and [2027](https://vakithesaplama.diyanet.gov.tr/icerik.php?icerik=159) Diyanet calendars. Half-days follow the lawyer's answer above.
- The [Eskişehir Barosu directory](https://eskisehirbarosu.org.tr/iletisim) lists the Adli Yardım Bürosu phone and email separately from the switchboard. Check the [application information](https://eskisehirbarosu.org.tr/adli-yardim-burosu) again before public use.
- The default in-memory database reads the current seed at startup. For an existing `--db` file, back it up and use a new file for the demo. Changing the seed alone does not migrate a saved database.

## Changing rules

Published rules cannot be edited or deleted; database triggers enforce this. To change a rule, close the old one by setting `valid_to`, then add a new rule set version. Validity periods for the same document type cannot overlap. See tests T-50..T-53.
