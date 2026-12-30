"""Command-line demo of the rule engine.

Examples:
    python -m deadline_engine init-db demo.db
    python -m deadline_engine calc --db demo.db --doc-type GENERAL_PAYMENT_ORDER \
        --method STANDARD --event-date 2026-12-14 --confirmed --today 2026-12-16 --ics son-gun.ics
    python -m deadline_engine serve          # web interface on http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

from .engine import DeadlineEngine
from .ics import build_ics
from .models import CaseInput, DocumentType, NotificationMethod, Status
from .repository import Repository, init_db


def _parse_date(value: str | None) -> date | None:
    """Parse an ISO date, or return ``None`` for an empty value."""
    return date.fromisoformat(value) if value else None


def build_parser() -> argparse.ArgumentParser:
    """Return the argument parser for the two sub-commands."""
    parser = argparse.ArgumentParser(prog="deadline_engine", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init-db", help="create and seed a SQLite database")
    p_init.add_argument("path", type=Path)

    p_calc = sub.add_parser("calc", help="calculate a last day")
    p_calc.add_argument("--db", type=Path, required=True)
    p_calc.add_argument("--doc-type", choices=[t.value for t in DocumentType], required=True)
    p_calc.add_argument("--method", choices=[m.value for m in NotificationMethod], required=True)
    p_calc.add_argument("--event-date", help="ISO date of the starting event; omit if missing")
    p_calc.add_argument("--issue-date", help="ISO date the document was drawn up (never used as start)")
    p_calc.add_argument("--read-date", help="e-Tebligat read date (informational)")
    p_calc.add_argument("--confirmed", action="store_true", help="the user confirmed all fields")
    p_calc.add_argument("--same-day-confirmed", action="store_true",
                        help="the user confirmed service on the issue date")
    p_calc.add_argument("--today", default=date.today().isoformat(), help="ISO date of 'today'")
    p_calc.add_argument("--ics", type=Path, help="write an .ics reminder to this path")

    p_serve = sub.add_parser("serve", help="start the local web interface")
    p_serve.add_argument("--db", type=Path, default=None,
                         help="optional SQLite file; by default the database is kept in memory")
    p_serve.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")),
                         help="TCP port (default: $PORT or 8000)")
    p_serve.add_argument("--host", default="127.0.0.1",
                         help="127.0.0.1 = this computer only (default); 0.0.0.0 when deployed online")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point. Returns a process exit code (0 = date shown, 1 = no date)."""
    args = build_parser().parse_args(argv)

    if args.command == "init-db":
        init_db(args.path).close()
        print(f"Veri tabanı hazır: {args.path}")
        return 0

    if args.command == "serve":
        from .web import serve  # imported lazily so the CLI stays light
        serve(args.db, args.port, args.host)
        return 0

    if not args.db.exists():
        print(f"Veri tabanı bulunamadı: {args.db}. Önce 'init-db' çalıştırın.", file=sys.stderr)
        return 2
    conn = init_db(args.db)
    engine = DeadlineEngine(Repository(conn))
    case = CaseInput(
        document_type=DocumentType(args.doc_type),
        notification_method=NotificationMethod(args.method),
        event_date=_parse_date(args.event_date),
        user_confirmed=args.confirmed,
        issue_date=_parse_date(args.issue_date),
        read_date=_parse_date(args.read_date),
        same_day_confirmed=args.same_day_confirmed,
    )
    result = engine.calculate(case, today=date.fromisoformat(args.today))

    print(f"Durum     : {result.status.value}")
    print(f"Gerekçe   : {', '.join(result.reasons)}")
    print(f"Mesaj     : {result.message}")
    if result.status is Status.OK:
        print(f"Tebliğ    : {result.notification_date:%d.%m.%Y}")
        print(f"Son gün   : {result.office_deadline}")
        print(f"            {result.electronic_deadline}")
        print(f"Kalan gün : {result.days_left}")
        for line in result.adjustments:
            print(f"Not       : {line}")
        print(f"Kural     : {result.rule.code} ({result.rule.legal_basis}), "
              f"sürüm {result.rule.rule_set_version}")
        if result.urgent_notice:
            print(f"ACİL      : {result.urgent_notice}")
        print(f"Uyarı     : {result.warning}")
        if args.ics:
            args.ics.write_text(build_ics(result), encoding="utf-8", newline="")
            print(f"Hatırlatıcı: {args.ics}")
    if result.legal_aid:
        print(f"Adli yardım: {result.legal_aid.name} ({result.legal_aid.city})")
    conn.close()
    return 0 if result.status is Status.OK else 1


if __name__ == "__main__":
    raise SystemExit(main())
