# Test cases

Source for report Sections 4.5 (test design) and 5.3 (executed tests).
All documents and dates are fictional. Every expected date was worked out by hand on
a calendar before the code was run. Run all tests with `python -m pytest -v`.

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
| T-12 | Open question 1 | General payment order, standard, Tue 19.05.2026 | + 7 = Tue 26.05 (arife, half day) → not extended, flagged | 26.05.2026 |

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
| T-31 | SG-UYR-05 | Last day 16.12; today 16.12 or 15.12 → REFER; today 14.12 → OK | REFER / OK |
| T-32 | SG-SÜR-01 | Calculation reaches 2028, whose holidays are not checked | REFER |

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

## Not covered by automated tests

- OCR and language-model extraction (FG-01..FG-05): measured separately in the analysis trial.
- Usability (acceptance test): 5 volunteers with the Figma prototype; at least 4 must find the last day and notice the missing-date warning without help.
- Performance (FOG-03) and security (FOG-10..FOG-12): design targets only in this prototype.
