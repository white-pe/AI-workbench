from __future__ import annotations

from starlette.datastructures import Headers

from linli_workbench.core.config import get_settings

AIBRIDGE_KEY_HEADER = "X-Linli-Aibridge-Key"


def aibridge_key_required() -> bool:
    key = get_settings().linli_aibridge_api_key
    return bool(key and key.strip())


def is_health_path(path: str) -> bool:
    settings = get_settings()
    health_path = f"{settings.api_prefix.rstrip('/')}/health"
    normalized = path.rstrip("/") or "/"
    return normalized == health_path or normalized.endswith("/health")


def validate_aibridge_key(headers: Headers) -> bool:
    expected = get_settings().linli_aibridge_api_key
    if not expected or not expected.strip():
        return True
    provided = headers.get(AIBRIDGE_KEY_HEADER) or headers.get("x-linli-aibridge-key")
    return provided == expected
