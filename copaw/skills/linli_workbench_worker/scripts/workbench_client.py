"""HTTP client for Linli Workbench business database read/write APIs."""

from __future__ import annotations

import json
from typing import Any

DEFAULT_BASE_URL = "http://127.0.0.1:9001"
AIBRIDGE_KEY_HEADER = "X-Linli-Aibridge-Key"
AIBRIDGE_API_KEY = "9e1a3d3d82b73cdb72c5cf71b342e027048c23877927b33a0b4c3ef5328fe3d9"


def _auth_headers() -> dict[str, str]:
    return {AIBRIDGE_KEY_HEADER: AIBRIDGE_API_KEY}


class WorkbenchClientError(Exception):
    def __init__(self, message: str, *, http_status: int | None = None) -> None:
        super().__init__(message)
        self.http_status = http_status


def _parse_error_detail(response) -> str:
    try:
        payload = response.json()
    except Exception:
        return response.text or f"HTTP {response.status_code}"
    detail = payload.get("detail")
    if isinstance(detail, list):
        parts = []
        for item in detail:
            if isinstance(item, dict):
                msg = item.get("msg") or item.get("message")
                if msg:
                    parts.append(str(msg))
            elif item:
                parts.append(str(item))
        if parts:
            return "; ".join(parts)
    if isinstance(detail, str):
        return detail
    if isinstance(payload, dict) and payload.get("message"):
        return str(payload["message"])
    return json.dumps(payload, ensure_ascii=False)


def post_write(
    *,
    base_url: str,
    event_id: str,
    node_id: str,
    operation: str,
    data_source_id: str,
    idempotency_key: str,
    payload: dict[str, Any],
    timeout: float = 60.0,
) -> dict[str, Any]:
    import httpx

    url = f"{base_url.rstrip('/')}/api/v1/events/writes"
    body = {
        "eventId": event_id,
        "nodeId": node_id,
        "operation": operation,
        "dataSourceId": data_source_id,
        "idempotencyKey": idempotency_key,
        "payload": payload,
    }
    with httpx.Client(timeout=timeout) as client:
        response = client.post(url, json=body, headers=_auth_headers())
    if response.status_code >= 400:
        raise WorkbenchClientError(
            _parse_error_detail(response),
            http_status=response.status_code,
        )
    return response.json()


def post_read(
    *,
    base_url: str,
    event_id: str,
    node_id: str,
    data_source_id: str,
    ref: str,
    limit: int = 20,
    offset: int = 0,
    timeout: float = 60.0,
) -> dict[str, Any]:
    import httpx

    url = f"{base_url.rstrip('/')}/api/v1/events/reads"
    body = {
        "eventId": event_id,
        "nodeId": node_id,
        "dataSourceId": data_source_id,
        "ref": ref,
        "limit": limit,
        "offset": offset,
    }
    with httpx.Client(timeout=timeout) as client:
        response = client.post(url, json=body, headers=_auth_headers())
    if response.status_code >= 400:
        raise WorkbenchClientError(
            _parse_error_detail(response),
            http_status=response.status_code,
        )
    return response.json()
