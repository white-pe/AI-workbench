#!/usr/bin/env python3
"""Parse documents via MinerU and write Markdown outputs with NDJSON summaries."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from mineru_client import (  # noqa: E402
    MinerUError,
    extract_markdown,
    parse_files,
    parse_status_completed,
)


@dataclass
class InputItem:
    source: str
    local_path: Path
    stem: str
    temp_dir: Path | None = None


def emit_ndjson(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False), flush=True)


def _filename_from_url(url: str) -> str:
    name = Path(urlparse(url).path).name
    if not name or "." not in name:
        return "download.bin"
    return name


def download_url(url: str, timeout: float) -> tuple[InputItem | None, dict[str, Any] | None]:
    try:
        import httpx
    except ImportError:
        return None, {
            "ok": False,
            "source": url,
            "stem": Path(_filename_from_url(url)).stem,
            "error": "httpx not installed; run: pip install -r requirements.txt",
        }

    filename = _filename_from_url(url)
    stem = Path(filename).stem
    temp_dir = Path(tempfile.mkdtemp(prefix="mineru_dl_"))
    local_path = temp_dir / filename

    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            response = client.get(url)
            response.raise_for_status()
        local_path.write_bytes(response.content)
    except Exception as exc:
        shutil.rmtree(temp_dir, ignore_errors=True)
        return None, {
            "ok": False,
            "source": url,
            "stem": stem,
            "error": str(exc),
        }

    return (
        InputItem(source=url, local_path=local_path, stem=stem, temp_dir=temp_dir),
        None,
    )


def resolve_inputs(
    paths: list[str],
    urls: list[str],
    timeout: float,
) -> tuple[list[InputItem], list[dict[str, Any]]]:
    items: list[InputItem] = []
    failures: list[dict[str, Any]] = []

    for raw in paths:
        path = Path(raw).expanduser()
        if not path.is_file():
            failures.append(
                {
                    "ok": False,
                    "source": raw,
                    "stem": path.stem or Path(raw).name,
                    "error": f"file not found: {raw}",
                }
            )
            continue
        resolved = path.resolve()
        items.append(InputItem(source=raw, local_path=resolved, stem=resolved.stem))

    for url in urls:
        item, failure = download_url(url, timeout)
        if failure is not None:
            failures.append(failure)
            continue
        assert item is not None
        items.append(item)

    return items, failures


def cleanup_items(items: list[InputItem]) -> None:
    seen: set[Path] = set()
    for item in items:
        if item.temp_dir is None or item.temp_dir in seen:
            continue
        seen.add(item.temp_dir)
        shutil.rmtree(item.temp_dir, ignore_errors=True)


def validate_args(args: argparse.Namespace) -> dict[str, Any] | None:
    input_count = len(args.files) + len(args.urls)
    if input_count == 0:
        return {"ok": False, "error": "no input files or --url"}

    has_output = args.output is not None
    has_output_dir = args.output_dir is not None
    if has_output == has_output_dir:
        return {"ok": False, "error": "specify exactly one of --output or --output-dir"}

    if input_count == 1 and not has_output:
        return {"ok": False, "error": "single input requires --output"}
    if input_count > 1 and not has_output_dir:
        return {"ok": False, "error": "multiple inputs require --output-dir"}

    return None


def output_path_for(item: InputItem, args: argparse.Namespace) -> Path:
    if args.output is not None:
        return args.output.expanduser().resolve()
    assert args.output_dir is not None
    return (args.output_dir.expanduser() / f"{item.stem}.md").resolve()


def process_batch(
    items: list[InputItem],
    args: argparse.Namespace,
) -> bool:
    had_failure = False

    try:
        response = parse_files(
            [item.local_path for item in items],
            timeout=args.timeout,
        )
    except MinerUError as exc:
        http_status = getattr(exc, "http_status", None)
        for item in items:
            row: dict[str, Any] = {
                "ok": False,
                "source": item.source,
                "stem": item.stem,
                "error": str(exc),
            }
            if http_status is not None:
                row["httpStatus"] = http_status
            emit_ndjson(row)
        return True

    mineru_status = response.get("status", "")
    results = response.get("results")
    if not isinstance(results, dict):
        results = {}

    if args.output_dir is not None:
        args.output_dir.expanduser().mkdir(parents=True, exist_ok=True)

    for item in items:
        out_path = output_path_for(item, args)
        row: dict[str, Any] = {
            "source": item.source,
            "stem": item.stem,
            "outputPath": str(out_path),
        }
        status_str = mineru_status if isinstance(mineru_status, str) else str(mineru_status)

        try:
            if not results:
                if parse_status_completed(mineru_status):
                    raise ValueError("results empty")
                raise ValueError(f"status not completed: {status_str}")

            markdown = extract_markdown(results, item.stem)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(markdown, encoding="utf-8")
            row.update(
                {
                    "ok": True,
                    "charCount": len(markdown),
                    "mineruStatus": status_str,
                }
            )
            emit_ndjson(row)
        except Exception as exc:
            row.update(
                {
                    "ok": False,
                    "error": str(exc),
                    "mineruStatus": status_str,
                }
            )
            emit_ndjson(row)
            had_failure = True

    return had_failure


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Parse documents via MinerU to Markdown.")
    parser.add_argument("files", nargs="*", help="Local file paths")
    parser.add_argument(
        "--url",
        action="append",
        default=[],
        dest="urls",
        help="URL to download and parse (repeatable)",
    )
    parser.add_argument("--output", type=Path, help="Output .md path (single input only)")
    parser.add_argument(
        "--output-dir",
        type=Path,
        dest="output_dir",
        help="Output directory for multiple inputs",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=180.0,
        help="HTTP timeout in seconds (default: 180)",
    )
    args = parser.parse_args(argv)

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

    arg_error = validate_args(args)
    if arg_error is not None:
        emit_ndjson(arg_error)
        return 2

    items, failures = resolve_inputs(args.files, args.urls, args.timeout)
    for failure in failures:
        emit_ndjson(failure)

    had_failure = bool(failures)

    if not items:
        return 1 if had_failure else 2

    try:
        if process_batch(items, args):
            had_failure = True
    finally:
        cleanup_items(items)

    return 1 if had_failure else 0


if __name__ == "__main__":
    raise SystemExit(main())
