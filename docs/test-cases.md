# Test cases

Source for report Sections 4.5 (test design) and 5.3 (executed tests).
The sample case documents are fictional. Run the full suite with `python -m pytest -v -rs` and check skips.
The recorded Linux run (`test-run.txt`, 30 December 2026) covers the whole suite: 171 passed, 86% coverage, Turkish OCR included.

## Unit tests: date calculation (`tests/test_engine.py::test_last_day`)

| ID | Requirement / rule | Input (type, method, event date) | Hand calculation | Expected last day |
|---|---|---|---|---|
| T-01 | SG-SÜR-02, -03 | General payment order, standard, Mon 07.12.2026 | 07.12 + 7 = Mon 14.12 | 14.12.2026 |
| T-02 | SG-SÜR-09, -03 | Bill payment order, standard, Mon 07.12.2026 | + 5 = Sat 12.12 → Mon | 14.12.2026 |
| T-03 | SG-SÜR-03 | Bill payment order, door affixing, Sun 27.12.2026 | + 5 = Fri 01.01.2027 (holiday) → Sat, Sun → Mon | 04.01.2027 |
| T-04 | SG-SÜR-03 | General payment order, standard, Mon 26.10.2026 | + 7 = Mon 02.11; 28–29.10 inside period are counted | 02.11.2026 |
| T-05 | SG-SÜR-07 | General payment order, electronic, arrival Tue 01.12.2026 | Served end of 5th day: Sun 06.12; + 7 = Sun 13.12 → Mon | 14.12.2026 |
| T-05b | SG-SÜR-07 | As T-05 with read date 02.12.2026 | Read date ignored | 14.12.2026 |
| T-06 | SG-SÜR-08 | General payment order, door affixing, Thu 03.12.2026 | + 7 = Thu 10.12 (muhtar pickup date irrelevant) | 10.12.2026 |
| T-07 | SG-SÜR-05, -06 | Civil judgment, standard, Mon 13.07.2026 | + 14 = Mon 27.07 (in recess) → 31.08 + 7 | 07.09.2026 |
| T-08 | SG-SÜR-04 | General payment order, standard, Mon 20.07.2026 | + 7 = Mon 27.07; no recess for enforcement | 27.07.2026 |
| T-09 | SG-SÜR-06 | Civil judgment, standard, Mon 17.08.2026 | + 14 = Mon 31.08 (last recess day) → 07.09 | 07.09.2026 |
| T-10 | SG-SÜR-06 | Civil judgment, standard, Tue 25.08.2026 | + 14 = Tue 08.09; outside recess | 08.09.2026 |
| T-11 | SG-SÜR-03 | General payment order, standard, Wed 20.05.2026 | + 7 = Wed 27.05 (Kurban 1) → 28, 29, 30 holiday, 31 Sun → Mon | 01.06.2026 |
| T-12 | SG-SÜR-03, lawyer's answer 3 | General payment order, standard, Tue 19.05.2026 | + 7 = Tue 26.05 (arife, half day) → not extended; offices until 13.00, UYAP until 23.59 | 26.05.2026 |

## Unit tests: result content

| ID | Requirement | Check |
|---|---|---|
| T-13 | FG-10, SG-UYR-03, SG-SÜR-03 | Result shows rule code, rule-set version, service date, method, both end times (office / UYAP), warning text and legal aid office |
| T-14 | SG-UYR-04 | Explanation says what the document states ("bildiriyor"); no "etmelisiniz", "haklısınız", "usulsüz", "zamanaşımı" |

## Unit tests: no date is produced

| ID | Requirement | Situation | Expected status |
|---|---|---|---|
| T-20 | SG-UYR-01, FG-08 | Event date missing | NEEDS_INPUT |
| T-21 | SG-UYR-02 | Only the issue date is known | NEEDS_INPUT (issue date not used) |
| T-22 | FG-07 | User has not confirmed the fields | NEEDS_INPUT |
| T-23 | FG-06 | Event date after today | NEEDS_INPUT |
| T-24 | FG-06 | Event date more than 365 days old, not re-confirmed | NEEDS_INPUT |
| T-25 | FG-16 | Document type unknown | REFER |
| T-26 | SG-UYR-06 | Out-of-scope document | REFER (+ legal aid info) |
| T-27 | SG-UYR-05 | Method of service unknown | REFER |
| T-28 | SG-UYR-05 | Irregular service suspected / strategy question | REFER |
| T-29 | SG-UYR-07, FG-03 | A field is unreadable | NEW_IMAGE_REQUIRED |
| T-30 | SG-UYR-05 | Period already expired (01.12 + 7 = 08.12 < 16.12) | REFER |
| T-31 | SG-UYR-05 | Last day 16.12; today 16.12, 15.12 or 14.12 | OK with 16.12; urgent notice at 0 and 1 days left, none at 2 |
| T-32 | SG-SÜR-01 | Calculation reaches 2028, whose holidays are not checked | REFER |

## Unit tests: design patterns (`tests/test_engine.py`)

| ID | Design element | Check |
|---|---|---|
| T-33 | Chain of Responsibility (`checks.py`) | When several checks fail at once, the first link in the order of Figure 9 decides: unreadable image → unknown type → missing date → missing confirmation |
| T-34 | Strategy (`notification.py`) | Every known method of service has a strategy (UNKNOWN has none and is referred); standard and door affixing use the event date, electronic adds 5 days |

## Unit tests: calendar and reminder (`tests/test_calendar_and_ics.py`)

| ID | Requirement | Check |
|---|---|---|
| T-40 | SG-SÜR-03 | Saturday, Sunday, full holiday = non-working; half day = working |
| T-41 | SG-SÜR-06 | Recess extension on 20.07 and 31.08, not on 19.07 or 01.09 |
| T-42 | FG-11 | .ics is an all-day event on the last day, with alarms 3 days and 1 day before; lines ≤ 75 octets |
| T-43 | FG-08 | No .ics can be produced when no date was shown |

## Database tests (`tests/test_database.py`)

| ID | Requirement | Check |
|---|---|---|
| T-50 | FOG-09 | A rule overlapping an existing validity period is rejected |
| T-51 | FOG-09 | Closing the old rule, then adding a new version, is accepted |
| T-52 | FOG-09 | Changing a published rule is rejected |
| T-53 | FOG-09 | Deleting a published rule is rejected |
| T-54 | 3.2.5 | A field marked `missing` cannot carry a value |
| T-55 | FOG-07 | Deleting a session deletes its fields |

## Integration tests: web interface (`tests/test_web.py`)

| ID | Requirement | Check |
|---|---|---|
| T-60 | – | The page loads; responses are not cached (`Cache-Control: no-store`) |
| T-61 | SG-SÜR-02 | `/api/calculate` returns the same last day as T-01 (14.12.2026) and legal aid info |
| T-62 | FG-07 | Without confirmation the API returns NEEDS_INPUT and no date |
| T-63 | FG-11 | `/api/ics` returns a calendar file for 14.12.2026 |
| T-64 | FG-08 | `/api/ics` refuses (409) when no date is shown |
| T-65 | – | Malformed input (not JSON, unknown type, wrong date format, wrong field type) → 400, no crash |
| T-66 | FOG-11 | The demo server binds to 127.0.0.1 only |
| T-67 | – | Legal aid page, CSS and JS are served with the right content type |
| T-68 | FOG-11 | Paths outside the allow-list (including `../` attempts) return 404 |
| T-69 | FG-12 | `/api/legal-aid` returns the office stored in the database |
| T-70 | FOG-07 | Without `--db` the server writes no file and answers 8 parallel requests correctly |
| T-71 | – | A database path that cannot be created gives a readable error instead of a traceback |

## Manual checks of the web page (browser)

| Check | Expected |
|---|---|
| Age range 60+ | Text size switches to "Çok büyük"; root font size 23 px |
| Age range 40–59 | "Büyük"; 20 px; kept after reload |
| High contrast | Black background, yellow text, header text readable |
| "Örnek sonucu göster" | Result for a delivery yesterday; on 16.12.2026: 22.12.2026, 6 days, yellow |
| T-07 with today 14.07.2026 | 07.09.2026, 55 days, green "Zamanınız var" |
| T-01 with today 12.12.2026 | 14.12.2026, 2 days, red "Süre çok az" |
| `/?demo` vs `/` | Presenter panel only with `?demo` |
| Mobile width (390 px) | One column, no horizontal scrolling |

## Expert-confirmed rules and their tests (FOG-04)

FOG-04 asks the rule engine to pass every scenario the experts confirmed. Each answer of
the calls A1 and A2 (analysis report, Appendix D) is covered by at least one test.

| Question | Confirmed answer | Tests |
|---|---|---|
| 1 | Payment order 7 days, day of service not counted; bill (kambiyo) 5 days | T-01, T-02, T-04 |
| 2 | Last day on a holiday → first working day; office end vs UYAP 23.59 | T-02, T-03, T-11, T-13 |
| 3 | No judicial recess extension for enforcement | T-08 |
| 4 | Istinaf 2 weeks; enforcement court decisions and final decisions excluded | T-07, T-10, T-26 |
| 5 | Recess 20.07–31.08, period ending inside it extends to 7 days after | T-07, T-09, T-10, T-41 |
| 6 | e-Tebligat served at end of 5th day after arrival; read date irrelevant; holidays inside the 5 days count | T-05, T-05b |
| 7 | Door affixing date counts; collection from the muhtar does not | T-03, T-06 |
| 8 | Warning shows the date and method used, irregular service, legal aid | T-13 |
| 9 | Describe what the document says, no directives | T-14 |
| 10 | No date for unclear service, irregular service, expired, out-of-scope, strategy questions | T-26–T-30 |

## Requirements and how each one is verified

"Figma" means that the requirement is also shown in the Figma prototype.

| Req. | Verified by | Level |
|---|---|---|
| FG-01 Upload photo or PDF | Figma screens 1–2; T-92–T-96; acceptance task K-1 (4/5 unaided) | Integration |
| FG-02 Read PDF text layer, OCR otherwise | T-80–T-103; Turkish Tesseract OCR tests; acceptance task K-1 (4/5 unaided) | Implemented in prototype |
| FG-03 New image when reading fails | T-29, T-33 | Unit |
| FG-04 Separate fields for action, source, period, event | `CaseInput`, `session_field`; T-54 | Unit, database |
| FG-05 Plain explanation with source line | T-14; Figma screen 3 | Unit, acceptance |
| FG-06 Date validity and suspicious year | T-23, T-24, T-65 | Unit, integration |
| FG-07 Confirmation before calculation | T-22, T-33, T-62 | Unit, integration |
| FG-08 No date without date or confirmation | T-20, T-21, T-43, T-64 | Unit, integration |
| FG-09 Rule engine computes supported periods | T-01–T-12 | Unit |
| FG-10 Basis, method and SG-UYR-03 warning shown | T-13, T-61 | Unit, integration |
| FG-11 .ics reminder | T-42, T-63 | Unit, integration |
| FG-12 Legal aid information on every result | T-13, T-26, T-69; manual check | Unit, integration, system |
| FG-13 Read aloud | Manual check "Sesli oku"; acceptance task K-4 (2/5 unaided) | System |
| FG-14 Information notice and consent before upload | Figma screen 1 | Acceptance |
| FG-15 Feedback on an explanation (C) | Not implemented | – |
| FG-16 Document type decides the rule | T-02, T-25, T-26 | Unit |
| FOG-01 Main flow in at most three tasks | Acceptance tasks K-1 (4/5), K-2 (4/5) and K-4 (2/5 unaided) | Partly met |
| FOG-02 WCAG 2.1 AA text size, contrast, text labels | Manual checks above; mobile 390 px | System |
| FOG-03 Explanation within 15 s | `scripts/llm_denemesi.py` records the time; no run with a real model yet | Not measured |
| FOG-04 All expert-confirmed scenarios pass | Table above | Unit |
| FOG-05 OCR match ≥ 90 % | OCR unit/integration tests; systematic accuracy on real phone photos not measured | Accuracy target not yet measured |
| FOG-06 Every result traceable to rule codes | `reasons` in every result; T-13 | Unit |
| FOG-07 No document stored, data minimised | T-55, T-70 | Database, integration |
| FOG-08 No personal legal advice | T-14, T-28 | Unit |
| FOG-09 Versioned rules, separate from code | T-50–T-53 | Database |
| FOG-10 Encryption | Design only (local demo, no personal data) | Not in prototype |
| FOG-11 Access limited | T-66, T-68 | Integration |
| FOG-12 Purpose, retention, deletion | `purge_expired_sessions` (PostgreSQL design); Figma screen 1 | Design |

## Document upload / OCR (`tests/test_ocr.py`, `tests/test_web.py`)

All documents are fictional. T-92 and T-96 require Tesseract with the Turkish (`tur`) language pack. Both passed in the recorded run.

| ID | Requirement | Check |
|---|---|---|
| T-80 | FG-05 | Dates in `07.12.2026`, `7/12/2026` and `7 Aralık 2026` form are found; invalid dates and file numbers are ignored |
| T-81 | FG-04, FG-05, SG-UYR-02 | Payment order delivered in person: type, method, service date 07.12.2026, issue date 02.12.2026 kept separate; the objection period "7 gün" is chosen over the 10-day payment period |
| T-82 | SG-SÜR-08, SG-SÜR-09 | Kambiyo order served by door affixing: event = affixing date 27.12.2026; period "5 gün" |
| T-83 | SG-SÜR-07 | e-Tebligat: event = arrival 01.12.2026; read date 03.12.2026 kept separate |
| T-84 | FG-16 | Civil judgment: decision date is not the service date; a date without a label is listed, not assigned |
| T-85 | SG-UYR-01 | No labelled service date → event date stays empty (never guessed) |
| T-86 | SG-UYR-06 | Criminal court document → out of scope |
| T-87 | FG-16 | Unrelated text → UNKNOWN, no method, no date |
| T-88 | FG-03 | Low OCR confidence and missing fields → fields marked unreadable (new photo) |
| T-89 | FOG-07 | The response contains field suggestions only, not the document text |
| T-90 | – | File type decided by its signature (PDF, JPEG, PNG) |
| T-91 | – | Other file types and files over 10 MB are refused |
| T-92 | FG-01, FG-02 | A rendered image of a fictional payment order is read end to end with Tesseract |
| T-93 | FG-01 | A PDF with a text layer is read without OCR |
| T-94 | FG-14 | Upload without the consent flag → 400 |
| T-95 | – | Wrong type → 415; over 10 MB → 413 (browser gets the message, not a reset) |
| T-96 | FOG-07 | Upload of a fictional photo returns suggestions, not the text |
| T-97 | – | Unavailable OCR for a file that needs it → 501. Manual entry stays available. Text PDFs are independent (T-123). |
| T-98 | FOG-10 | Rate limiter: more than the allowed uploads per window are refused, then allowed again |
| T-99 | FOG-11 | Security headers and a boolean `available` at `/api/ocr-status`. See T-123 for `pdf_text`. |
| T-100 | FG-02 | Tilted (±8°), upside-down and sideways photos are straightened and read (needs Tesseract) |
| T-101 | FG-07 | In a weaker reading, a date is certain only if two readings agree; otherwise the user is asked to check it |
| T-102 | FG-16 | A title with one misread letter is recognised but marked uncertain; with two it stays UNKNOWN |
| T-103 | FG-02 | A turned photo that is read clearly but with a broken title is read again in other ways |

Manual browser check with `docs/ornek-belgeler/` (today = 08.12.2026): the phone photo of sample 1 pre-fills Ödeme emri / Elden teslim / 07.12.2026 / issue 02.12.2026 with source lines and leaves the confirmation unticked; after confirming, the result is 14.12.2026. The PDF (sample 3) is read from its text layer: e-Tebligat, arrival 01.12.2026, read 03.12.2026. Sample 5 leaves the date empty and says the service date was not found.

## Additional checks (`tests/test_verification.py`, 29 December 2026)

Run `python -m unittest discover -s tests -p test_verification.py -v`. T-123 requires `pdfplumber`.
These API checks use the local HTTP server. They do not operate a browser, a camera or Tesseract.

| ID | What to verify |
|---|---|
| T-104–T-107 | Explicit form number, payment vs objection, unsupported documents, final judgments |
| T-108–T-111 | Conflicting forms or periods, mismatch against rule, expressed weeks |
| T-112–T-115 | No confirmation, malformed metadata, missing and conflicting dates |
| T-116–T-118 | Year boundary, 2026–27 holidays, changing the type of an excluded upload |
| T-119–T-122 | Calendar delivery and refusals, typed booleans, bureau contact, consent |
| T-123 | Extract then calculate for fictional text PDFs 3, 6, 7 and 8 |

## Lawyer's written answer and SG-UYR-06 exclusions (`tests/test_expert_rules.py`)

| ID | Requirement | Check |
|---|---|---|
| T-124 | SG-SÜR-03 | Wed 21.10.2026 + 7 = 28.10 (half day): not extended, offices until 13.00, UYAP until 23.59 |
| T-125 | SG-SÜR-03 | Tue 19.05.2026 + 7 = 26.05 (Kurban eve): same closing time |
| T-126 | SG-SÜR-03 | An ordinary working day keeps "mesai bitimi" and has no 13.00 notice |
| T-127 | SG-SÜR-03 | Sat 12.12.2026 → Mon 14.12.2026 for both the office and UYAP |
| T-128 | SG-UYR-06 | Final judgment or case heard during the recess → REFER, no date, no .ics |
| T-129 | SG-SÜR-06 | The recess extension names its exception (HMK art. 103) |
| T-130 | SG-SÜR-05 | The registration-date and fee note appears for an appeal only |

## Issue date mixed up with the service date (`tests/test_issue_date.py`)

| ID | Requirement | Check |
|---|---|---|
| T-131 | SG-UYR-02, FG-06 | Served 01.12, issued 02.12.2026 → never a date, even with the same-day flag |
| T-132 | SG-UYR-02 | Both 02.12.2026, not confirmed → ask, no date |
| T-133 | SG-UYR-02 | Both 02.12.2026, confirmed → 02.12 + 7 = 09.12.2026 |
| T-134 | SG-SÜR-02 | Served 03.12.2026 → 10.12.2026, with or without an issue date |
| T-135 | FG-07 | The date conflict is reported before the missing confirmation |
| T-136 | FG-08, FG-11 | `/api/calculate` and `/api/ics` need the flag |
| T-137 | – | The flag must be a JSON boolean |

## Plain-language explanation (`tests/test_llm.py`, stand-in model)

| ID | Requirement | Check |
|---|---|---|
| T-138 | – | Off without settings; an online service must use HTTPS |
| T-139 | FOG-07 | Names, addresses and file numbers are dropped; dates and amounts are masked |
| T-140 | FOG-06 | An answer that quotes the document and keeps its period is accepted |
| T-141 | SG-UYR-04, FOG-06, FOG-08 | Invented quote, date, changed period or advice → rejected |
| T-142 | – | Free text instead of JSON → rejected |
| T-143 | FG-05 | With the second consent the explanation is added; no date is sent |
| T-144 | FG-14 | Without the second consent nothing is sent |
| T-145 | FG-16 | A contradictory document is not sent |
| T-146 | – | A service error leaves the fields unchanged |
| T-147 | SG-SÜR-01 | Extra fields in the answer never reach the form |
| T-148 | – | The effort setting is validated and sent only if set |
| T-149 | – | A refused request reports its HTTP status (429 = quota) |

## Five HTTP scenarios (S01–S05, 29 December 2026)

Run `python -m unittest discover -s tests -p test_scenarios.py -v` with Python 3.11+.
The [recorded run](senaryo-sonuclari.txt) checks missing dates, electronic arrival and reminders,
appeal text, matching dates under different rules and propagation of the half-day warning into
the calendar. These are automated checks of prototype behaviour. No participants or legal
reviewers are counted.

## Not covered by automated tests

- OCR on real documents (FG-01..FG-05): only fictional and simulated photos are tested automatically; use printed fictional documents for the classroom demo. The language model only explains; the quality and speed of a real model's answers are not measured (tests use a stand-in server).
- Usability (acceptance) test: run with 5 participants on 29–30 December 2026 and **not passed** (one critical error each in K-3 and K-5; mean SUS 71.5). Some dates in the record could not have been shown by the version used until 30 December when "today" is 2026-12-08, because that version showed no date with fewer than 2 days left (SG-UYR-05). The engine was changed after the test to show the date with an urgent notice; this does not confirm the record. The K-2 to K-4 results are provisional until the team finds the cause. See report section 5.3, tables 20–22.
- Performance (FOG-03) and security (FOG-10..FOG-12): design targets only in this prototype.
