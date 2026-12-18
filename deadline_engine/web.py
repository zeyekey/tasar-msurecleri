"""Local web interface for the rule engine (demo only).

Uses only the standard library. The server listens on 127.0.0.1, so it is reachable
from the same computer only. Nothing the user enters is stored: requests only read
rules from the database, compute, and forget the input (FOG-07). By default the
database lives in memory, so no file needs to be written.

Endpoints:
    GET  /                 deadline calculator page
    GET  /adli-yardim      legal aid page
    GET  /static/<file>    style.css and app.js (fixed allow-list)
    GET  /api/legal-aid    legal aid office contact details as JSON
    POST /api/calculate    JSON in, JSON result out
    POST /api/ics          JSON in, .ics file out (only for a confirmed last day)
"""

from __future__ import annotations

import json
import sqlite3
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .engine import DeadlineEngine
from .ics import build_ics
from .models import CaseInput, DeadlineResult, DocumentType, NotificationMethod, Status
from .repository import Repository, init_db

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_BODY_BYTES = 10_000

# Only these files are served; no path from the request reaches the file system.
PAGES: dict[str, tuple[str, str]] = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/adli-yardim": ("adli-yardim.html", "text/html; charset=utf-8"),
    "/static/style.css": ("style.css", "text/css; charset=utf-8"),
    "/static/app.js": ("app.js", "text/javascript; charset=utf-8"),
}


class BadRequest(ValueError):
    """Raised when the request body cannot be turned into a :class:`CaseInput`."""


def _opt_date(payload: dict[str, Any], key: str) -> date | None:
    """Read an optional ISO date field."""
    value = payload.get(key)
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise BadRequest(f"invalid date in '{key}'") from exc


def parse_case(payload: dict[str, Any]) -> tuple[CaseInput, date]:
    """Convert a JSON payload into a case and the 'today' date.

    Args:
        payload: Decoded JSON body from the page.

    Returns:
        The case and the date to treat as today (the demo can override it).

    Raises:
        BadRequest: If a field has an unknown value.
    """
    try:
        doc = DocumentType(payload.get("document_type", ""))
        method = NotificationMethod(payload.get("notification_method", ""))
    except ValueError as exc:
        raise BadRequest("unknown document type or notification method") from exc
    unreadable = payload.get("unreadable_fields") or []
    if not isinstance(unreadable, list) or not all(isinstance(x, str) for x in unreadable):
        raise BadRequest("'unreadable_fields' must be a list of strings")
    case = CaseInput(
        document_type=doc,
        notification_method=method,
        event_date=_opt_date(payload, "event_date"),
        user_confirmed=bool(payload.get("user_confirmed")),
        issue_date=_opt_date(payload, "issue_date"),
        read_date=_opt_date(payload, "read_date"),
        year_reconfirmed=bool(payload.get("year_reconfirmed")),
        unreadable_fields=tuple(unreadable),
        irregular_notification_suspected=bool(payload.get("irregular_notification_suspected")),
        user_asks_strategy=bool(payload.get("user_asks_strategy")),
    )
    today = _opt_date(payload, "today") or date.today()
    return case, today


def result_to_json(result: DeadlineResult) -> dict[str, Any]:
    """Serialise a result for the page; dates are given as dd.mm.yyyy and ISO."""

    def fmt(d: date | None) -> dict[str, str] | None:
        return None if d is None else {"iso": d.isoformat(), "tr": f"{d:%d.%m.%Y}"}

    rule = result.rule
    aid = result.legal_aid
    return {
        "status": result.status.value,
        "reasons": result.reasons,
        "message": result.message,
        "notification_date": fmt(result.notification_date),
        "last_day": fmt(result.last_day),
        "days_left": result.days_left,
        "adjustments": result.adjustments,
        "office_deadline": result.office_deadline,
        "electronic_deadline": result.electronic_deadline,
        "warning": result.warning,
        "rule": None if rule is None else {
            "code": rule.code,
            "action": rule.action,
            "legal_basis": rule.legal_basis,
            "authority": rule.authority,
            "version": rule.rule_set_version,
        },
        "legal_aid": None if aid is None else {
            "name": aid.name, "city": aid.city, "location": aid.location, "phone": aid.phone,
            "email": aid.email, "address": aid.address, "url": aid.url,
        },
    }


class DatabaseUnavailable(RuntimeError):
    """Raised when the database file given with ``--db`` cannot be opened."""


class Database:
    """Gives request handlers a connection, either to a file or to shared memory.

    In memory (the default) the rules are loaded once at start-up from the SQL files
    and one connection is shared, guarded by a lock. With a file path, each request
    opens its own connection.
    """

    def __init__(self, path: Path | None) -> None:
        """Open or create the database; see :class:`DatabaseUnavailable`."""
        self.path = path
        self._lock = threading.Lock()
        self._shared: sqlite3.Connection | None = None
        if path is None:
            self._shared = init_db(":memory:", check_same_thread=False)
            return
        try:
            init_db(path).close()
        except sqlite3.OperationalError as exc:
            raise DatabaseUnavailable(
                f"Veri tabanı dosyası açılamadı: {path} ({exc}).\n"
                "Klasöre yazma izni olmayabilir. --db seçeneğini kullanmadan çalıştırın "
                "(veri tabanı bellekte tutulur) veya yazılabilir bir klasör verin."
            ) from exc

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """Yield a connection for one request."""
        if self._shared is not None:
            with self._lock:
                yield self._shared
            return
        conn = init_db(self.path)  # type: ignore[arg-type]
        try:
            yield conn
        finally:
            conn.close()

    def close(self) -> None:
        """Close the shared in-memory connection, if any."""
        if self._shared is not None:
            self._shared.close()
            self._shared = None


def make_handler(db: Database) -> type[BaseHTTPRequestHandler]:
    """Build a request handler class bound to ``db``."""

    class Handler(BaseHTTPRequestHandler):
        """Serves the page and the two JSON endpoints."""

        server_version = "HukukAsistaniDemo/0.1"

        def log_message(self, fmt: str, *args: Any) -> None:  # noqa: D102
            # Log method and path only; never the request body (it may hold dates).
            print(f"{self.command} {self.path.split('?')[0]} -> {args[1] if len(args) > 1 else ''}")

        # ------------------------------------------------------------ helpers
        def _send(self, status: HTTPStatus, body: bytes, content_type: str,
                  extra: dict[str, str] | None = None) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for key, value in (extra or {}).items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: HTTPStatus, data: dict[str, Any]) -> None:
            self._send(status, json.dumps(data, ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8")

        def _read_payload(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > MAX_BODY_BYTES:
                raise BadRequest("empty or too large request body")
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise BadRequest("body is not valid JSON") from exc
            if not isinstance(payload, dict):
                raise BadRequest("body must be a JSON object")
            return payload

        def _calculate(self, payload: dict[str, Any]) -> DeadlineResult:
            case, today = parse_case(payload)
            with db.connect() as conn:
                return DeadlineEngine(Repository(conn)).calculate(case, today=today)

        # ------------------------------------------------------------ routes
        def do_GET(self) -> None:  # noqa: N802
            """Serve the pages, static files and legal aid details."""
            path = self.path.split("?")[0]
            if path in PAGES:
                filename, content_type = PAGES[path]
                self._send(HTTPStatus.OK, (STATIC_DIR / filename).read_bytes(), content_type)
            elif path == "/api/legal-aid":
                with db.connect() as conn:
                    aid = Repository(conn).legal_aid_office()
                self._json(HTTPStatus.OK, {} if aid is None else {
                    "name": aid.name, "city": aid.city, "location": aid.location,
                    "phone": aid.phone, "email": aid.email, "address": aid.address, "url": aid.url,
                })
            else:
                self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            """Handle /api/calculate and /api/ics."""
            try:
                payload = self._read_payload()
                if self.path == "/api/calculate":
                    self._json(HTTPStatus.OK, result_to_json(self._calculate(payload)))
                elif self.path == "/api/ics":
                    result = self._calculate(payload)
                    if result.status is not Status.OK or result.last_day is None:
                        self._json(HTTPStatus.CONFLICT, {"error": "no confirmed last day"})
                        return
                    filename = f"son-gun-{result.last_day:%Y%m%d}.ics"
                    self._send(HTTPStatus.OK, build_ics(result).encode("utf-8"),
                               "text/calendar; charset=utf-8",
                               {"Content-Disposition": f'attachment; filename="{filename}"'})
                else:
                    self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
            except BadRequest as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

    return Handler


class DemoServer(ThreadingHTTPServer):
    """Threading server that stays quiet when a browser drops a connection early."""

    daemon_threads = True

    def __init__(self, address: tuple[str, int], db: Database) -> None:
        """Bind to ``address`` and serve requests from ``db``."""
        self.db = db
        super().__init__(address, make_handler(db))

    def server_close(self) -> None:
        """Close the socket and the database."""
        super().server_close()
        self.db.close()

    def handle_error(self, request: Any, client_address: Any) -> None:
        """Ignore client disconnects (refresh, prefetch); report anything else."""
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionAbortedError, ConnectionResetError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


def create_server(db_path: Path | None = None, port: int = 8000) -> ThreadingHTTPServer:
    """Create (but do not start) the demo server on 127.0.0.1.

    Args:
        db_path: Optional SQLite file (created if missing). ``None`` keeps the
            database in memory, loaded from ``db/schema_sqlite.sql`` and ``db/seed.sql``.
        port: TCP port; ``0`` picks a free port (used by tests).

    Raises:
        DatabaseUnavailable: If ``db_path`` cannot be opened or created.
    """
    db = Database(db_path)
    try:
        return DemoServer(("127.0.0.1", port), db)
    except BaseException:
        db.close()
        raise


def serve(db_path: Path | None = None, port: int = 8000) -> None:
    """Run the demo server until Ctrl+C."""
    try:
        server = create_server(db_path, port)
    except DatabaseUnavailable as exc:
        raise SystemExit(str(exc)) from exc
    except OSError as exc:
        raise SystemExit(
            f"Port {port} kullanılamıyor ({exc}). Başka bir port deneyin: --port 8001"
        ) from exc
    where = "bellekte" if db_path is None else str(db_path)
    print(f"Veri tabanı: {where}")
    print(f"Demo hazır: http://127.0.0.1:{server.server_address[1]}  (durdurmak için Ctrl+C)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nSunucu durduruldu.")
    finally:
        server.server_close()
