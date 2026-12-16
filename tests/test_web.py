"""Integration tests for the local web interface (page + JSON API + .ics)."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from deadline_engine.web import create_server


@pytest.fixture()
def base_url(tmp_path: Path) -> Iterator[str]:
    """Start the server on a free port for one test."""
    server = create_server(tmp_path / "web.db", port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def post(url: str, body: Any) -> tuple[int, bytes, dict[str, str]]:
    """POST JSON and return status, body and headers (also for 4xx responses)."""
    data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as res:
            return res.status, res.read(), dict(res.headers)
    except urllib.error.HTTPError as err:
        return err.code, err.read(), dict(err.headers)


T01 = {
    "document_type": "GENERAL_PAYMENT_ORDER",
    "notification_method": "STANDARD",
    "event_date": "2026-12-07",
    "user_confirmed": True,
    "today": "2026-12-08",
}


def test_t60_page_served(base_url: str) -> None:
    """T-60: the interface loads and is not cached."""
    with urllib.request.urlopen(base_url + "/") as res:
        html = res.read().decode("utf-8")
        assert res.headers["Cache-Control"] == "no-store"
    assert "Tebligat Süre Asistanı" in html


@pytest.mark.parametrize(("path", "ctype", "marker"), [
    ("/adli-yardim", "text/html", "Adli Yardım Bürosu'na başvuru"),
    ("/static/style.css", "text/css", ".site-header"),
    ("/static/app.js", "text/javascript", "use strict"),
])
def test_t67_site_files_served(base_url: str, path: str, ctype: str, marker: str) -> None:
    """T-67: the legal aid page and the shared CSS/JS are served with the right type."""
    with urllib.request.urlopen(base_url + path) as res:
        assert res.headers["Content-Type"].startswith(ctype)
        assert marker in res.read().decode("utf-8")


@pytest.mark.parametrize("path", ["/static/../repository.py", "/static/index.css", "/../db/seed.sql"])
def test_t68_only_allow_listed_files(base_url: str, path: str) -> None:
    """T-68: any other path returns 404; no file outside the allow-list is served."""
    with pytest.raises(urllib.error.HTTPError) as err:
        urllib.request.urlopen(base_url + path)
    assert err.value.code == 404


def test_t69_legal_aid_api(base_url: str) -> None:
    """T-69: the legal aid page reads its contact details from the database (FG-12)."""
    with urllib.request.urlopen(base_url + "/api/legal-aid") as res:
        data = json.loads(res.read())
    assert data["name"] == "Eskişehir Barosu Adli Yardım Bürosu"
    assert data["city"] == "Eskişehir"
    assert data["location"] == "Eskişehir Adalet Sarayı, Z-27 no'lu oda"
    assert data["phone"] == "0 222 240 14 00"
    assert data["email"] == "bilgi@eskisehirbarosu.org.tr"
    assert data["url"].startswith("https://eskisehirbarosu.org.tr/")


def test_t61_calculate_ok(base_url: str) -> None:
    """T-61: the API returns the same last day as unit test T-01."""
    status, body, _ = post(base_url + "/api/calculate", T01)
    data = json.loads(body)
    assert status == 200
    assert data["status"] == "OK"
    assert data["last_day"] == {"iso": "2026-12-14", "tr": "14.12.2026"}
    assert data["rule"]["code"] == "SG-SÜR-02"
    assert data["legal_aid"]["name"].startswith("Eskişehir")


def test_t62_unconfirmed_has_no_date(base_url: str) -> None:
    """T-62: without confirmation the API returns no date (FG-07)."""
    status, body, _ = post(base_url + "/api/calculate", {**T01, "user_confirmed": False})
    data = json.loads(body)
    assert status == 200 and data["status"] == "NEEDS_INPUT" and data["last_day"] is None


def test_t63_ics_download(base_url: str) -> None:
    """T-63: the .ics endpoint returns a calendar file for a confirmed date."""
    status, body, headers = post(base_url + "/api/ics", T01)
    assert status == 200
    assert headers["Content-Type"].startswith("text/calendar")
    assert 'filename="son-gun-20261214.ics"' in headers["Content-Disposition"]
    assert b"DTSTART;VALUE=DATE:20261214" in body


def test_t64_ics_refused_without_date(base_url: str) -> None:
    """T-64: no .ics is produced when no date is shown (FG-08)."""
    status, _, _ = post(base_url + "/api/ics", {**T01, "event_date": None})
    assert status == 409


@pytest.mark.parametrize("body", [
    b"not json",
    {"document_type": "PIZZA", "notification_method": "STANDARD"},
    {**T01, "event_date": "07.12.2026"},
    {**T01, "unreadable_fields": "event_date"},
])
def test_t65_bad_requests_rejected(base_url: str, body: Any) -> None:
    """T-65: malformed input is rejected with 400 instead of crashing."""
    status, _, _ = post(base_url + "/api/calculate", body)
    assert status == 400


def test_t66_server_is_local_only(tmp_path: Path) -> None:
    """T-66: the demo server binds to 127.0.0.1 only."""
    server = create_server(tmp_path / "w.db", port=0)
    try:
        assert server.server_address[0] == "127.0.0.1"
    finally:
        server.server_close()


def test_t70_in_memory_default_needs_no_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T-70: without --db the server writes no file and still answers (Windows fix)."""
    monkeypatch.chdir(tmp_path)
    server = create_server(None, port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}"
        results = []
        workers = [threading.Thread(target=lambda: results.append(post(url + "/api/calculate", T01)))
                   for _ in range(8)]
        for w in workers:
            w.start()
        for w in workers:
            w.join()
        assert len(results) == 8
        assert all(json.loads(body)["last_day"]["iso"] == "2026-12-14" for _, body, _ in results)
        assert list(tmp_path.iterdir()) == []
    finally:
        server.shutdown()
        server.server_close()


def test_t71_unwritable_db_path_gives_clear_error(tmp_path: Path) -> None:
    """T-71: a database path that cannot be created raises a readable error."""
    from deadline_engine.web import DatabaseUnavailable

    with pytest.raises(DatabaseUnavailable, match="açılamadı"):
        create_server(tmp_path / "missing-folder" / "demo.db", port=0)
