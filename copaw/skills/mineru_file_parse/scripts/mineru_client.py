"""MinerU synchronous /file_parse HTTP client."""

from __future__ import annotations

import mimetypes
from pathlib import Path
from typing import Any

MINERU_BASE_URL = "http://118.196.73.66:8000"

BACKEND = "hybrid-auto-engine"
PARSE_METHOD = "auto"
RETURN_MD = True


class MinerUError(Exception):
    def __init__(self, message: str, *, http_status: int | None = None) -> None:
        super().__init__(message)
        self.http_status = http_status


class MinerUValidationError(MinerUError):
    pass


class MinerUHttpError(MinerUError):
    pass


def build_parse_url(base_url: str) -> str:
    return f"{base_url.rstrip('/')}/file_parse"


def _guess_mime(path: Path) -> str:
    mime, _ = mimetypes.guess_type(str(path))
    return mime or "application/octet-stream"


def format_validation_error(body: dict[str, Any]) -> str:
    details = body.get("detail")
    if not isinstance(details, list):
        return "validation error"
    parts: list[str] = []
    for item in details:
        if not isinstance(item, dict):
            continue
        loc = item.get("loc", [])
        msg = item.get("msg", "")
        loc_str = ".".join(str(part) for part in loc) if isinstance(loc, list) else str(loc)
        parts.append(f"{loc_str}: {msg}")
    return "; ".join(parts) if parts else "validation error"


def parse_status_completed(status: Any) -> bool:
    return isinstance(status, str) and status.lower() == "completed"


def extract_markdown(results: dict[str, Any], stem: str) -> str:
    if not results:
        raise ValueError("results empty")
    entry = results.get(stem)
    if entry is None:
        entry = next(iter(results.values()), None)
    if not isinstance(entry, dict):
        raise ValueError(f"no result for stem {stem!r}")
    for key in ("md_content", "text", "markdown"):
        value = entry.get(key)
        if isinstance(value, str) and value.strip():
            return value
    raise ValueError(f"no markdown content for stem {stem!r}")


def parse_files(
    file_paths: list[Path],
    *,
    timeout: float,
) -> dict[str, Any]:
    import httpx

    if not file_paths:
        raise ValueError("no files to parse")

    url = build_parse_url(MINERU_BASE_URL)
    multipart_files: list[tuple[str, tuple[str, bytes, str]]] = []
    for path in file_paths:
        resolved = path.resolve()
        if not resolved.is_file():
            raise FileNotFoundError(str(resolved))
        multipart_files.append(
            ("files", (resolved.name, resolved.read_bytes(), _guess_mime(resolved)))
        )

    data = {
        "backend": BACKEND,
        "parse_method": PARSE_METHOD,
        "return_md": RETURN_MD,
    }

    with httpx.Client(timeout=timeout) as client:
        response = client.post(url, files=multipart_files, data=data)

    if response.status_code == 422:
        try:
            body = response.json()
        except Exception:
            body = {}
        if not isinstance(body, dict):
            body = {}
        raise MinerUValidationError(
            format_validation_error(body),
            http_status=422,
        )

    if response.status_code >= 400:
        snippet = response.text[:500]
        raise MinerUHttpError(f"HTTP {response.status_code}: {snippet}", http_status=response.status_code)

    try:
        payload = response.json()
    except Exception as exc:
        raise MinerUHttpError(f"invalid JSON response: {exc}", http_status=response.status_code) from exc

    if not isinstance(payload, dict):
        raise MinerUHttpError("response is not a JSON object", http_status=response.status_code)

    return payload
