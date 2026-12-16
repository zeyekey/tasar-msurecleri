-- PostgreSQL design of the proposed real system (report Section 4.2).
-- The prototype runs on SQLite (schema_sqlite.sql) with the same tables and rules.
-- Requires PostgreSQL 14+.

CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TYPE rule_set_status   AS ENUM ('draft', 'published', 'retired');
CREATE TYPE document_type     AS ENUM ('GENERAL_PAYMENT_ORDER', 'BILL_PAYMENT_ORDER', 'CIVIL_JUDGMENT');
CREATE TYPE field_status      AS ENUM ('extracted', 'user_corrected', 'missing', 'unreadable');

CREATE TABLE rule_set (
    rule_set_id  SERIAL PRIMARY KEY,
    version      TEXT NOT NULL UNIQUE,
    status       rule_set_status NOT NULL,
    reviewed_by  TEXT,
    reviewed_on  DATE,
    note         TEXT
);

CREATE TABLE deadline_rule (
    rule_id                 SERIAL PRIMARY KEY,
    rule_set_id             INTEGER NOT NULL REFERENCES rule_set(rule_set_id),
    code                    TEXT NOT NULL,
    doc_type                document_type NOT NULL,
    action                  TEXT NOT NULL,
    period_value            INTEGER NOT NULL CHECK (period_value > 0),
    period_unit             TEXT NOT NULL CHECK (period_unit IN ('day', 'week')),
    authority               TEXT NOT NULL,
    judicial_recess_applies BOOLEAN NOT NULL,
    legal_basis             TEXT NOT NULL,
    validity                DATERANGE NOT NULL,       -- [valid_from, valid_to)
    -- Constraint: no two rules for the same document type may be valid on the same day.
    EXCLUDE USING gist (doc_type WITH =, validity WITH &&)
);

-- Trigger: published rules are immutable except for closing an open validity range.
CREATE FUNCTION protect_published_rule() RETURNS trigger AS $$
DECLARE s rule_set_status;
BEGIN
    SELECT status INTO s FROM rule_set WHERE rule_set_id = OLD.rule_set_id;
    IF s <> 'published' THEN
        RETURN COALESCE(NEW, OLD);
    END IF;
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'published rules cannot be deleted';
    END IF;
    IF upper_inf(OLD.validity) AND NOT upper_inf(NEW.validity)
       AND lower(NEW.validity) = lower(OLD.validity)
       AND (NEW.rule_set_id, NEW.code, NEW.doc_type, NEW.action, NEW.period_value,
            NEW.period_unit, NEW.authority, NEW.judicial_recess_applies, NEW.legal_basis)
         = (OLD.rule_set_id, OLD.code, OLD.doc_type, OLD.action, OLD.period_value,
            OLD.period_unit, OLD.authority, OLD.judicial_recess_applies, OLD.legal_basis)
    THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'published rules are immutable; create a new rule set version';
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_protect_published_rule
BEFORE UPDATE OR DELETE ON deadline_rule
FOR EACH ROW EXECUTE FUNCTION protect_published_rule();

CREATE TABLE holiday (
    holiday_date DATE PRIMARY KEY,
    name         TEXT NOT NULL,
    kind         TEXT NOT NULL CHECK (kind IN ('national', 'religious')),
    half_day     BOOLEAN NOT NULL DEFAULT FALSE,
    source       TEXT NOT NULL
);

CREATE TABLE calendar_coverage (
    year        INTEGER PRIMARY KEY,
    checked_on  DATE NOT NULL,
    note        TEXT
);

CREATE TABLE judicial_recess (
    recess_id       SERIAL PRIMARY KEY,
    start_month_day CHAR(5) NOT NULL,
    end_month_day   CHAR(5) NOT NULL,
    extension_days  INTEGER NOT NULL CHECK (extension_days > 0),
    legal_basis     TEXT NOT NULL,
    validity        DATERANGE NOT NULL,
    EXCLUDE USING gist (validity WITH &&)
);

CREATE TABLE warning_text (
    code        TEXT PRIMARY KEY,
    template    TEXT NOT NULL,
    valid_from  DATE NOT NULL
);

CREATE TABLE legal_aid_office (
    office_id     SERIAL PRIMARY KEY,
    name          TEXT NOT NULL,
    city          TEXT NOT NULL,
    location      TEXT,
    phone         TEXT,
    email         TEXT,
    address       TEXT,
    url           TEXT,
    last_checked  DATE,
    note          TEXT
);

CREATE TABLE session (
    session_id  UUID PRIMARY KEY,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at  TIMESTAMPTZ NOT NULL,
    CHECK (expires_at > created_at)
);

CREATE TABLE session_field (
    session_id   UUID NOT NULL REFERENCES session(session_id) ON DELETE CASCADE,
    field_name   TEXT NOT NULL CHECK (field_name IN
                     ('document_type', 'action', 'source_line', 'period_expression',
                      'notification_method', 'event_date', 'issue_date', 'read_date')),
    value        TEXT,
    status       field_status NOT NULL,
    confirmed    BOOLEAN NOT NULL DEFAULT FALSE,
    rule_version TEXT,
    PRIMARY KEY (session_id, field_name),
    CHECK (status NOT IN ('missing', 'unreadable') OR value IS NULL)
);

-- Function: the rule that applies to a document type on a given notification date.
CREATE FUNCTION find_rule(p_doc_type document_type, p_on DATE)
RETURNS SETOF deadline_rule AS $$
    SELECT r.*
    FROM deadline_rule r
    JOIN rule_set s USING (rule_set_id)
    WHERE s.status = 'published'
      AND r.doc_type = p_doc_type
      AND r.validity @> p_on;
$$ LANGUAGE sql STABLE;

-- Procedure: delete expired sessions and their fields (FOG-07, FOG-12).
-- Intended to run from a scheduler (e.g. pg_cron) every few minutes.
CREATE PROCEDURE purge_expired_sessions()
LANGUAGE sql AS $$
    DELETE FROM session WHERE expires_at < now();
$$;
