#!/usr/bin/env python3
"""Read/write business database rows via Linli Workbench HTTP API."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from workbench_client import (  # noqa: E402
    DEFAULT_BASE_URL,
    WorkbenchClientError,
    post_read,
    post_write,
)

DEFAULT_READ_LIMIT = 20
MAX_READ_LIMIT = 100


def emit_ndjson(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False), flush=True)


def _load_payload(raw: str) -> dict[str, Any]:
    path = Path(raw)
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return json.loads(raw)


def _validate_read_pagination(limit: int, offset: int) -> str | None:
    if limit < 1 or limit > MAX_READ_LIMIT:
        return f"limit must be between 1 and {MAX_READ_LIMIT}"
    if offset < 0:
        return "offset must be >= 0"
    return None


def cmd_read(args: argparse.Namespace) -> int:
    err = _validate_read_pagination(args.limit, args.offset)
    if err:
        emit_ndjson({"ok": False, "error": err})
        return 2
    try:
        result = post_read(
            base_url=args.base_url,
            event_id=args.event_id,
            node_id=args.node_id,
            data_source_id=args.data_source_id,
            ref=args.ref,
            limit=args.limit,
            offset=args.offset,
            timeout=args.timeout,
        )
    except WorkbenchClientError as exc:
        row: dict[str, Any] = {"ok": False, "ref": args.ref, "error": str(exc)}
        if exc.http_status is not None:
            row["httpStatus"] = exc.http_status
        emit_ndjson(row)
        return 1

    data = result.get("data") or {}
    rows = data.get("rows") if isinstance(data.get("rows"), list) else []
    emit_ndjson(
        {
            "ok": True,
            "ref": args.ref,
            "tableKey": data.get("tableKey"),
            "rowCount": len(rows),
            "pagination": data.get("pagination"),
            "rows": rows,
        }
    )
    return 0


def cmd_write(args: argparse.Namespace) -> int:
    try:
        payload = _load_payload(args.payload)
    except (json.JSONDecodeError, OSError) as exc:
        emit_ndjson({"ok": False, "error": f"invalid payload: {exc}"})
        return 2

    idempotency_key = args.idempotency_key
    if not idempotency_key:
        if args.run_id:
            idempotency_key = f"{args.event_id}:{args.node_id}:{args.run_id}"
        else:
            idempotency_key = f"{args.event_id}:{args.node_id}"

    try:
        result = post_write(
            base_url=args.base_url,
            event_id=args.event_id,
            node_id=args.node_id,
            operation=args.operation,
            data_source_id=args.data_source_id,
            idempotency_key=idempotency_key,
            payload=payload,
            timeout=args.timeout,
        )
    except WorkbenchClientError as exc:
        row = {
            "ok": False,
            "operation": args.operation,
            "error": str(exc),
        }
        if exc.http_status is not None:
            row["httpStatus"] = exc.http_status
        emit_ndjson(row)
        return 1

    emit_ndjson(
        {
            "ok": True,
            "operation": args.operation,
            "resultRefs": result.get("resultRefs"),
            "mergedStructured": result.get("mergedStructured"),
        }
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Linli workbench business database CLI")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--timeout", type=float, default=60.0)
    sub = parser.add_subparsers(dest="command", required=True)

    read_p = sub.add_parser("read", help="Read schema table rows (paginated)")
    read_p.add_argument("--event-id", required=True)
    read_p.add_argument("--node-id", required=True)
    read_p.add_argument("--data-source-id", required=True)
    read_p.add_argument("--ref", required=True, help="e.g. schema.orders")
    read_p.add_argument("--limit", type=int, default=DEFAULT_READ_LIMIT)
    read_p.add_argument("--offset", type=int, default=0)

    write_p = sub.add_parser("write", help="Upsert a schema table row")
    write_p.add_argument("--event-id", required=True)
    write_p.add_argument("--node-id", required=True)
    write_p.add_argument("--data-source-id", required=True)
    write_p.add_argument("--operation", required=True, help="e.g. schema.orders.upsert")
    write_p.add_argument("--payload", required=True, help="JSON string or file path")
    write_p.add_argument("--idempotency-key", default=None)
    write_p.add_argument("--run-id", default=None)

    return parser


def main(argv: list[str] | None = None) -> int:
    try:
        import httpx  # noqa: F401
    except ImportError:
        emit_ndjson(
            {
                "ok": False,
                "error": "httpx not installed; run: pip install -r requirements.txt",
            }
        )
        return 2

    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "read":
        return cmd_read(args)
    if args.command == "write":
        return cmd_write(args)
    emit_ndjson({"ok": False, "error": f"unknown command: {args.command}"})
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
