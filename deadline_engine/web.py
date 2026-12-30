"""Web interface for the rule engine.

Uses only the standard library (OCR is optional, see :mod:`deadline_engine.ocr`). By
default the server listens on 127.0.0.1, so it is reachable from the same computer
only; ``--host 0.0.0.0`` is used when it is deployed online (see README, "Online"). Nothing the user enters is stored: requests only read
rules from the database, compute, and forget the input (FOG-07). By default the
database lives in memory, so no file needs to be written.

Endpoints:
    GET  /                 deadline calculator page
    GET  /adli-yardim      legal aid page
    GET  /static/<file>    style.css and app.js (fixed allow-list)
    GET  /api/legal-aid    legal aid office contact details as JSON
    POST /api/calculate    JSON in, JSON result out
    POST /api/ics          JSON in, .ics file out (only for a confirmed last day)
    GET  /api/ocr-status   whether uploads can be read on this server
    POST /api/extract?consent=1
                           raw PDF/image body in, field suggestions out (held in memory,
                           never stored; the full text is not returned). With ``&ai=1`` and a
                           configured model, a plain-language explanation is added.
"""

from __future__ import annotations

import json
import sqlite3
import sys
import threading
import time
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from . import llm, ocr
from .engine import DeadlineEngine
from .ics import build_ics
from .models import CaseInput, DeadlineResult, DocumentType, NotificationMethod, Status
from .repository import Repository, init_db

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_BODY_BYTES = 10_000
EXTRACT_LIMIT = 20             # uploads per client ...
EXTRACT_WINDOW_SECONDS = 600   # ... per 10 minutes
OCR_PARALLEL = 2               # OCR jobs at the same time (protects a small server)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'; "
        "base-uri 'none'; form-action 'self'"
    ),
}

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


def _flag(payload: dict[str, Any], key: str) -> bool:
    """A string such as 'false' must never count as a confirmed checkbox."""
    value = payload.get(key, False)
    if not isinstance(value, bool):
        raise BadRequest(f"'{key}' must be a boolean")
    return value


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
    period = payload.get("document_period_days")
    if period is not None and (type(period) is not int or period < 1):
        raise BadRequest("'document_period_days' must be a positive integer")
    issue = payload.get("extraction_issue")
    if issue not in (None, "OUT_OF_SCOPE", "CONFLICTING_EVIDENCE"):
        raise BadRequest("unknown extraction issue")
    case = CaseInput(
        document_period_days=period,
        extraction_issue=issue,
        document_type=doc,
        notification_method=method,
        event_date=_opt_date(payload, "event_date"),
        user_confirmed=_flag(payload, "user_confirmed"),
        issue_date=_opt_date(payload, "issue_date"),
        read_date=_opt_date(payload, "read_date"),
        year_reconfirmed=_flag(payload, "year_reconfirmed"),
        same_day_confirmed=_flag(payload, "same_day_confirmed"),
        unreadable_fields=tuple(unreadable),
        irregular_notification_suspected=_flag(payload, "irregular_notification_suspected"),
        user_asks_strategy=_flag(payload, "user_asks_strategy"),
        excluded_civil_case=_flag(payload, "excluded_civil_case"),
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
        "urgent_notice": result.urgent_notice,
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


class RateLimiter:
    """Sliding-window limit per client address (in memory, nothing persisted)."""

    def __init__(self, limit: int, window_seconds: float) -> None:
        """Allow ``limit`` events per ``window_seconds`` for each key."""
        self.limit = limit
        self.window = window_seconds
        self._events: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, now: float | None = None) -> bool:
        """Record an event for ``key`` and return False if it is over the limit."""
        now = time.monotonic() if now is None else now
        with self._lock:
            events = self._events.setdefault(key, deque())
            while events and now - events[0] > self.window:
                events.popleft()
            if len(events) >= self.limit:
                return False
            events.append(now)
            if len(self._events) > 10_000:  # keep memory bounded
                self._events = {k: v for k, v in self._events.items() if v}
            return True


def make_handler(db: Database, trust_proxy: bool = False,
                 llm_config: llm.Config | None = None) -> type[BaseHTTPRequestHandler]:
    """Build a request handler class bound to ``db``.

    Args:
        db: Database access.
        trust_proxy: Use ``X-Forwarded-For`` as the client address (only behind the
            hosting provider's proxy, never when serving locally).
        llm_config: Language model service; ``None`` turns the explanation off.
    """
    limiter = RateLimiter(EXTRACT_LIMIT, EXTRACT_WINDOW_SECONDS)
    ocr_slots = threading.BoundedSemaphore(OCR_PARALLEL)
    status_cache: dict[str, Any] = {}

    def ocr_status() -> dict[str, Any]:
        if not status_cache:
            status_cache.update(ocr.ocr_status())
        return status_cache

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
            for key, value in SECURITY_HEADERS.items():
                self.send_header(key, value)
            for key, value in (extra or {}).items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: HTTPStatus, data: dict[str, Any]) -> None:
            self._send(status, json.dumps(data, ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8")

        def _body_length(self) -> int:
            try:
                return int(self.headers.get("Content-Length") or 0)
            except ValueError as exc:
                raise BadRequest("invalid content length") from exc

        def _discard_body(self, length: int) -> None:
            """Drain bounded rejected requests without parsing or retaining the file.

            Closing with unread bytes can reset a Windows connection before the
            client receives our JSON error. Never allocate a whole rejected body.
            """
            self.close_connection = True
            if not 0 < length <= 2 * ocr.MAX_UPLOAD_BYTES:
                return
            self.connection.settimeout(10)
            while length > 0:
                chunk = self.rfile.read(min(65536, length))
                if not chunk:
                    break
                length -= len(chunk)

        def _read_payload(self) -> dict[str, Any]:
            length = self._body_length()
            if length <= 0 or length > MAX_BODY_BYTES:
                self._discard_body(length)
                raise BadRequest("empty or too large request body")
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise BadRequest("body is not valid JSON") from exc
            if not isinstance(payload, dict):
                raise BadRequest("body must be a JSON object")
            return payload

        def _client(self) -> str:
            if trust_proxy:
                forwarded = self.headers.get("X-Forwarded-For", "")
                if forwarded:
                    return forwarded.split(",")[0].strip()
            return self.client_address[0]

        def _extract(self) -> None:
            """Read an uploaded document in memory and return field suggestions."""
            query = self.path.partition("?")[2]
            length = self._body_length()
            if "consent=1" not in query.split("&"):
                self._discard_body(length)
                self._json(HTTPStatus.BAD_REQUEST, {"error": "consent required"})
                return
            if length <= 0:
                self._json(HTTPStatus.BAD_REQUEST, {"error": "empty upload"})
                return
            if length > ocr.MAX_UPLOAD_BYTES:
                self._discard_body(length)
                self._json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "file is larger than 10 MB"})
                return
            if not limiter.allow(self._client()):
                self._discard_body(length)
                self._json(HTTPStatus.TOO_MANY_REQUESTS, {"error": "too many uploads, try again later"})
                return
            data = self.rfile.read(length)
            try:
                with ocr_slots:
                    extraction = ocr.read_document(data)
            except ocr.UnsupportedDocument as exc:
                self._json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": str(exc)})
            except ocr.OcrUnavailable as exc:
                self._json(HTTPStatus.NOT_IMPLEMENTED, {"error": str(exc)})
            except Exception:  # noqa: BLE001 - a broken file must not crash the server
                self._json(HTTPStatus.UNPROCESSABLE_ENTITY, {"error": "the file could not be read"})
            else:
                answer = extraction.to_json()
                # A second, separate consent (FG-14). Contradictory or unreadable documents
                # are not explained.
                if (llm_config is not None and "ai=1" in query.split("&")
                        and self._can_explain(extraction)):
                    explanation = llm.explain(extraction.lines, llm_config)
                    answer["ai"] = explanation.to_json()
                    # Outcome only: neither the document nor the answer is logged (FOG-07).
                    print(f"Dil modeli yanıtı: {explanation.status} {explanation.reason}".rstrip(), flush=True)
                self._json(HTTPStatus.OK, answer)
            finally:
                del data  # the upload is not kept

        def _can_explain(self, extraction: ocr.Extraction) -> bool:
            """Supported, readable and consistent with the published rule for its type."""
            if extraction.extraction_issue or extraction.unreadable or not extraction.document_type:
                return False
            with db.connect() as conn:
                rule = Repository(conn).find_rule(DocumentType(extraction.document_type.value),
                                                  date.today())
            return rule is not None and extraction.document_period_days in (None, rule.period_days)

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
            elif path == "/api/ocr-status":
                self._json(HTTPStatus.OK, {
                    "available": bool(ocr_status().get("available")),
                    "pdf_text": ocr.pdf_text_available(),
                    "ai": llm_config is not None,
                    "ai_local": llm_config is not None and llm_config.is_local,
                })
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
            """Handle /api/calculate, /api/ics and /api/extract."""
            try:
                if self.path.split("?")[0] == "/api/extract":
                    self._extract()
                    return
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

    def __init__(self, address: tuple[str, int], db: Database, trust_proxy: bool = False,
                 llm_config: llm.Config | None = None) -> None:
        """Bind to ``address`` and serve requests from ``db``."""
        self.db = db
        super().__init__(address, make_handler(db, trust_proxy, llm_config))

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


def create_server(db_path: Path | None = None, port: int = 8000,
                  host: str = "127.0.0.1",
                  llm_config: llm.Config | None = None) -> ThreadingHTTPServer:
    """Create (but do not start) the server.

    Args:
        db_path: Optional SQLite file (created if missing). ``None`` keeps the
            database in memory, loaded from ``db/schema_sqlite.sql`` and ``db/seed.sql``.
        port: TCP port; ``0`` picks a free port (used by tests).
        host: ``127.0.0.1`` (default, this computer only) or ``0.0.0.0`` when deployed
            behind a hosting provider; then ``X-Forwarded-For`` is trusted for rate limits.
        llm_config: Language model service for the optional explanation (off by default).

    Raises:
        DatabaseUnavailable: If ``db_path`` cannot be opened or created.
    """
    db = Database(db_path)
    try:
        return DemoServer((host, port), db, trust_proxy=host != "127.0.0.1",
                          llm_config=llm_config)
    except BaseException:
        db.close()
        raise


def serve(db_path: Path | None = None, port: int = 8000, host: str = "127.0.0.1") -> None:
    """Run the server until Ctrl+C."""
    try:
        llm_config = llm.load_config()
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    try:
        server = create_server(db_path, port, host, llm_config)
    except DatabaseUnavailable as exc:
        raise SystemExit(str(exc)) from exc
    except OSError as exc:
        raise SystemExit(
            f"Port {port} kullanılamıyor ({exc}). Başka bir port deneyin: --port 8001"
        ) from exc
    where = "bellekte" if db_path is None else str(db_path)
    print(f"Veri tabanı: {where}")
    status = ocr.ocr_status()
    print("Belge okuma (OCR): " + ("açık" if status["available"] else f"kapalı ({status['reason']})"))
    if not status["available"] and ocr.pdf_text_available():
        print("Metin katmanlı PDF okuma açık. Fotoğraf ve taranmış PDF için Türkçe OCR gerekli.")
    if llm_config is None:
        print("Dil modeli: kapalı (LLM_BASE_URL ve LLM_MODEL tanımlı değil)")
    else:
        place = "yerel" if llm_config.is_local else "dış servis"
        effort = f", efor {llm_config.effort}" if llm_config.effort else ""
        print(f"Dil modeli: açık ({llm_config.model}{effort}, {place})")
    shown = "127.0.0.1" if host in ("127.0.0.1", "0.0.0.0") else host
    print(f"Demo hazır: http://{shown}:{server.server_address[1]}  (durdurmak için Ctrl+C)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nSunucu durduruldu.")
    finally:
        server.server_close()
