-- Runnable schema for the deadline rule engine (SQLite 3.35+).
-- The PostgreSQL design used in the report (Section 4.2) is in schema_postgres.sql.
-- No user document, image or personal data is stored in any rule table (FOG-07).

PRAGMA foreign_keys = ON;

-- A versioned set of deadline rules (FOG-09). Only 'published' sets are used.
CREATE TABLE IF NOT EXISTS rule_set (
    rule_set_id   INTEGER PRIMARY KEY,
    version       TEXT NOT NULL UNIQUE,
    status        TEXT NOT NULL CHECK (status IN ('draft', 'published', 'retired')),
    reviewed_by   TEXT,            -- expert codes only (e.g. 'A1, A2'), never names
    reviewed_on   TEXT,            -- ISO date
    note          TEXT
);

-- One supported deadline (SG-SÜR-02, -05, -09).
CREATE TABLE IF NOT EXISTS deadline_rule (
    rule_id                 INTEGER PRIMARY KEY,
    rule_set_id             INTEGER NOT NULL REFERENCES rule_set(rule_set_id),
    code                    TEXT NOT NULL,
    document_type           TEXT NOT NULL CHECK (document_type IN
                                ('GENERAL_PAYMENT_ORDER', 'BILL_PAYMENT_ORDER', 'CIVIL_JUDGMENT')),
    action                  TEXT NOT NULL,
    period_value            INTEGER NOT NULL CHECK (period_value > 0),
    period_unit             TEXT NOT NULL CHECK (period_unit IN ('day', 'week')),
    authority               TEXT NOT NULL,
    judicial_recess_applies INTEGER NOT NULL CHECK (judicial_recess_applies IN (0, 1)),
    legal_basis             TEXT NOT NULL,
    valid_from              TEXT NOT NULL,               -- ISO date, inclusive
    valid_to                TEXT,                        -- ISO date, exclusive; NULL = open
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

-- Constraint: validity periods of rules for the same document type must not overlap.
CREATE TRIGGER IF NOT EXISTS trg_rule_no_overlap_insert
BEFORE INSERT ON deadline_rule
WHEN EXISTS (
    SELECT 1 FROM deadline_rule r
    WHERE r.document_type = NEW.document_type
      AND (r.valid_to IS NULL OR r.valid_to > NEW.valid_from)
      AND (NEW.valid_to IS NULL OR NEW.valid_to > r.valid_from)
)
BEGIN
    SELECT RAISE(ABORT, 'overlapping validity period for this document type');
END;

CREATE TRIGGER IF NOT EXISTS trg_rule_no_overlap_update
BEFORE UPDATE OF valid_from, valid_to, document_type ON deadline_rule
WHEN EXISTS (
    SELECT 1 FROM deadline_rule r
    WHERE r.rule_id <> NEW.rule_id
      AND r.document_type = NEW.document_type
      AND (r.valid_to IS NULL OR r.valid_to > NEW.valid_from)
      AND (NEW.valid_to IS NULL OR NEW.valid_to > r.valid_from)
)
BEGIN
    SELECT RAISE(ABORT, 'overlapping validity period for this document type');
END;

-- Constraint: a published rule is immutable. The only allowed change is closing
-- an open rule once (setting valid_to) so that a new version can take over.
CREATE TRIGGER IF NOT EXISTS trg_published_rule_immutable
BEFORE UPDATE ON deadline_rule
WHEN (SELECT status FROM rule_set WHERE rule_set_id = OLD.rule_set_id) = 'published'
 AND NOT (
        OLD.valid_to IS NULL AND NEW.valid_to IS NOT NULL
    AND NEW.rule_set_id = OLD.rule_set_id AND NEW.code = OLD.code
    AND NEW.document_type = OLD.document_type AND NEW.action = OLD.action
    AND NEW.period_value = OLD.period_value AND NEW.period_unit = OLD.period_unit
    AND NEW.authority = OLD.authority
    AND NEW.judicial_recess_applies = OLD.judicial_recess_applies
    AND NEW.legal_basis = OLD.legal_basis AND NEW.valid_from = OLD.valid_from
 )
BEGIN
    SELECT RAISE(ABORT, 'published rules are immutable; create a new rule set version');
END;

CREATE TRIGGER IF NOT EXISTS trg_published_rule_no_delete
BEFORE DELETE ON deadline_rule
WHEN (SELECT status FROM rule_set WHERE rule_set_id = OLD.rule_set_id) = 'published'
BEGIN
    SELECT RAISE(ABORT, 'published rules cannot be deleted');
END;

-- Official holidays. Half days (arife, 28 October afternoon) are flagged separately.
CREATE TABLE IF NOT EXISTS holiday (
    holiday_date TEXT PRIMARY KEY,                   -- ISO date
    name         TEXT NOT NULL,
    kind         TEXT NOT NULL CHECK (kind IN ('national', 'religious')),
    half_day     INTEGER NOT NULL DEFAULT 0 CHECK (half_day IN (0, 1)),
    source       TEXT NOT NULL
);

-- Years for which the holiday list has been checked. The engine refuses to
-- produce a date that depends on an unchecked year (SG-SÜR-01).
CREATE TABLE IF NOT EXISTS calendar_coverage (
    year        INTEGER PRIMARY KEY,
    checked_on  TEXT NOT NULL,
    note        TEXT
);

-- Judicial recess (HMK m. 102-104; SG-SÜR-06).
CREATE TABLE IF NOT EXISTS judicial_recess (
    recess_id       INTEGER PRIMARY KEY,
    start_month_day TEXT NOT NULL,                   -- 'MM-DD'
    end_month_day   TEXT NOT NULL,                   -- 'MM-DD', inclusive
    extension_days  INTEGER NOT NULL CHECK (extension_days > 0),
    legal_basis     TEXT NOT NULL,
    valid_from      TEXT NOT NULL,
    valid_to        TEXT
);

-- User-facing warning and referral texts (SG-UYR).
CREATE TABLE IF NOT EXISTS warning_text (
    code        TEXT PRIMARY KEY,
    template    TEXT NOT NULL,
    valid_from  TEXT NOT NULL
);

-- Legal aid office contact details (FG-12). Filled from the bar's official source.
CREATE TABLE IF NOT EXISTS legal_aid_office (
    office_id     INTEGER PRIMARY KEY,
    name          TEXT NOT NULL,
    city          TEXT NOT NULL,
    location      TEXT,            -- office room inside the courthouse
    phone         TEXT,
    email         TEXT,
    address       TEXT,
    url           TEXT,
    last_checked  TEXT,
    note          TEXT
);

-- Session-scoped extracted fields (3.2.5). Holds field values only; the document
-- image and full text are never stored. Rows are deleted when the session expires.
CREATE TABLE IF NOT EXISTS session (
    session_id  TEXT PRIMARY KEY,
    created_at  TEXT NOT NULL,
    expires_at  TEXT NOT NULL,
    CHECK (expires_at > created_at)
);

CREATE TABLE IF NOT EXISTS session_field (
    session_id   TEXT NOT NULL REFERENCES session(session_id) ON DELETE CASCADE,
    field_name   TEXT NOT NULL CHECK (field_name IN
                     ('document_type', 'action', 'source_line', 'period_expression',
                      'notification_method', 'event_date', 'issue_date', 'read_date')),
    value        TEXT,
    status       TEXT NOT NULL CHECK (status IN
                     ('extracted', 'user_corrected', 'missing', 'unreadable')),
    confirmed    INTEGER NOT NULL DEFAULT 0 CHECK (confirmed IN (0, 1)),
    rule_version TEXT,
    PRIMARY KEY (session_id, field_name),
    CHECK (status NOT IN ('missing', 'unreadable') OR value IS NULL)
);
