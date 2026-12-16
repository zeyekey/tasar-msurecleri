# Deadline rule engine (prototype)

Part of the ESOGÜ Tasarım Süreçleri project *"Yapay Zekâ Destekli Hukuk ve Süreç Asistanı Botu"* (Section B, Group 1).

This module turns fields that were read from a legal document and **confirmed by the user** into a last day, or explains why it will not give one. It implements the rules from the analysis report (SG-SÜR-01..09, SG-UYR-01..07). It does not do OCR or language-model work; those stay in the Figma prototype and the analysis trial.

> All examples and test data are fictional. The output is informational and is not legal advice.

## Requirements

- Python 3.11 or newer (uses `enum.StrEnum`)
- `pytest` only for the tests (`requirements.txt`)
- No other dependencies: the database is SQLite from the standard library

## Quick start

```bash
cd rule-engine
python -m pip install -r requirements.txt
python -m pytest -v                               # 49 tests

python -m deadline_engine init-db demo.db
python -m deadline_engine calc --db demo.db \
    --doc-type CIVIL_JUDGMENT --method STANDARD \
    --event-date 2026-07-13 --confirmed --today 2026-07-14 --ics son-gun.ics
```

Exit code: `0` if a date was shown, `1` if not (needs input, new image or referral).

### Options of `calc`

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
rule-engine/
├── deadline_engine/
│   ├── models.py        # enums and dataclasses
│   ├── repository.py    # SQLite access, init_db()
│   ├── calendar.py      # working days, judicial recess
│   ├── engine.py        # checks and calculation (Figure 9 of the analysis report)
│   ├── ics.py           # .ics reminder
│   └── cli.py           # command-line demo
├── db/
│   ├── schema_sqlite.sql    # runnable schema, triggers and constraints
│   ├── seed.sql             # rules, 2026–2027 holidays, warning text
│   └── schema_postgres.sql  # design of the real system (report 4.2)
├── tests/                   # 49 unit and database tests
└── docs/test-cases.md       # test tables for report 4.5 and 5.3
```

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
4. **Where to file an istinaf appeal**: the authority text in `seed.sql` is a placeholder.
5. **Religious holiday dates for 2026–2027** come from press reports of the Diyanet calendar. Check them against the official calendar.
6. **Legal aid contact details** are empty on purpose. Copy them from the Eskişehir Barosu website.

## Changing rules

Published rules cannot be edited or deleted; database triggers enforce this. To change a rule, close the old one by setting `valid_to`, then add a new rule set version. Validity periods for the same document type cannot overlap. See tests T-50..T-53.
