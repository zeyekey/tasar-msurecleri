"""T-131 to T-137: the service date is compared with the issue date (SG-UYR-02, FG-06).

Expected dates were worked out by hand on the 2026 calendar. All cases are fictional.
"""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from datetime import date

import pytest

from deadline_engine import CaseInput, DeadlineEngine, DocumentType, NotificationMethod, Status
from deadline_engine.web import create_server

GEN = DocumentType.GENERAL_PAYMENT_ORDER
STD = NotificationMethod.STANDARD
ISSUE = date(2026, 12, 2)
TODAY = date(2026, 12, 4)


def make_case(event: date, issue: date | None = ISSUE, **extra: object) -> CaseInput:
    """Build a confirmed general payment order."""
    fields: dict[str, object] = {"user_confirmed": True, **extra}
    return CaseInput(document_type=GEN, notification_method=STD, event_date=event,
                     issue_date=issue, **fields)  # type: ignore[arg-type]


@pytest.mark.parametrize("same_day_confirmed", [False, True])
def test_t131_service_before_issue_has_no_date(engine: DeadlineEngine,
                                               same_day_confirmed: bool) -> None:
    """T-131: served 01.12, issued 02.12 -> never a date, even with the same-day flag."""
    r = engine.calculate(make_case(date(2026, 12, 1), same_day_confirmed=same_day_confirmed), TODAY)
    assert r.status is Status.NEEDS_INPUT
    assert r.last_day is None
    assert "EVENT_BEFORE_ISSUE" in r.reasons


def test_t132_same_day_needs_confirmation(engine: DeadlineEngine) -> None:
    """T-132: both dates 02.12 and not confirmed -> ask, no date (the K-3 mistake)."""
    r = engine.calculate(make_case(ISSUE), TODAY)
    assert r.status is Status.NEEDS_INPUT
    assert r.last_day is None
    assert "SAME_AS_ISSUE_DATE" in r.reasons


def test_t133_same_day_confirmed_calculates(engine: DeadlineEngine) -> None:
    """T-133: confirmed same-day service: Wed 02.12 + 7 = Wed 09.12.2026."""
    r = engine.calculate(make_case(ISSUE, same_day_confirmed=True), TODAY)
    assert r.status is Status.OK
    assert r.last_day == date(2026, 12, 9)


@pytest.mark.parametrize("issue", [ISSUE, None])
def test_t134_normal_order_unchanged(engine: DeadlineEngine, issue: date | None) -> None:
    """T-134: served Thu 03.12 + 7 = Thu 10.12.2026, with or without an issue date."""
    r = engine.calculate(make_case(date(2026, 12, 3), issue=issue), TODAY)
    assert r.status is Status.OK
    assert r.last_day == date(2026, 12, 10)


def test_t135_conflict_reported_before_confirmation(engine: DeadlineEngine) -> None:
    """T-135: the date conflict is reported before the missing confirmation."""
    r = engine.calculate(make_case(ISSUE, user_confirmed=False), TODAY)
    assert "SAME_AS_ISSUE_DATE" in r.reasons


@pytest.fixture()
def base_url() -> Iterator[str]:
    """A running server on a random local port."""
    server = create_server(None, port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()
    thread.join(timeout=5)


def post(url: str, payload: dict[str, object]) -> tuple[int, str]:
    """POST JSON and return the status and body."""
    req = urllib.request.Request(url, json.dumps(payload).encode(),
                                 {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as res:
            return res.status, res.read().decode()
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode()


def test_t136_api_and_calendar_need_confirmation(base_url: str) -> None:
    """T-136: without the flag neither endpoint gives a date; with it both do."""
    data: dict[str, object] = {
        "document_type": "GENERAL_PAYMENT_ORDER", "notification_method": "STANDARD",
        "event_date": "2026-12-02", "issue_date": "2026-12-02",
        "user_confirmed": True, "today": "2026-12-04"}
    status, body = post(base_url + "/api/calculate", data)
    assert status == 200 and json.loads(body)["last_day"] is None
    assert post(base_url + "/api/ics", data)[0] == 409
    data["same_day_confirmed"] = True
    status, body = post(base_url + "/api/calculate", data)
    assert status == 200 and json.loads(body)["last_day"]["iso"] == "2026-12-09"
    assert post(base_url + "/api/ics", data)[0] == 200


def test_t137_api_rejects_non_boolean_flag(base_url: str) -> None:
    """T-137: the flag must be a JSON boolean."""
    assert post(base_url + "/api/calculate", {
        "document_type": "GENERAL_PAYMENT_ORDER", "notification_method": "STANDARD",
        "event_date": "2026-12-02", "same_day_confirmed": "yes"})[0] == 400
