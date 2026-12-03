from __future__ import annotations

import base64
import hashlib
import hmac
import re
import time

from starlette.requests import Request

from linli_workbench.core.config import get_settings


def _signing_secret() -> str | None:
    secret = (get_settings().linli_aibridge_api_key or "").strip()
    return secret or None


def agent_file_access_tokens_enabled() -> bool:
    return _signing_secret() is not None


def issue_agent_file_access_token(event_id: str, file_id: str) -> str | None:
    secret = _signing_secret()
    if secret is None:
        return None
    settings = get_settings()
    expires_at = int(time.time()) + settings.agent_file_access_token_seconds
    message = f"{event_id}:{file_id}:{expires_at}"
    digest = hmac.new(
        secret.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    raw = f"{message}:{digest}"
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode().rstrip("=")


def verify_agent_file_access_token(token: str, event_id: str, file_id: str) -> bool:
    secret = _signing_secret()
    if secret is None or not token.strip():
        return False
    try:
        padded = token + "=" * (-len(token) % 4)
        raw = base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8")
        message, digest = raw.rsplit(":", 1)
        expected = hmac.new(
            secret.encode("utf-8"),
            message.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(digest, expected):
            return False
        token_event_id, token_file_id, expires_raw = message.split(":", 2)
        if token_event_id != event_id or token_file_id != file_id:
            return False
        return int(expires_raw) > int(time.time())
    except (ValueError, UnicodeDecodeError):
        return False


def _normalized_path(path: str) -> str:
    return path.rstrip("/") or "/"


def parse_agent_file_access_path(path: str) -> tuple[str, str] | None:
    settings = get_settings()
    prefix = settings.api_prefix.rstrip("/")
    pattern = re.compile(
        rf"^{re.escape(prefix)}/events/(?P<event_id>[^/]+)/files/(?P<file_id>[^/]+)/access$"
    )
    match = pattern.match(_normalized_path(path))
    if match is None:
        return None
    return match.group("event_id"), match.group("file_id")


def request_agent_file_access_token(request: Request) -> str | None:
    token = request.query_params.get("agentToken") or request.query_params.get("agent_token")
    if token is None:
        return None
    stripped = token.strip()
    return stripped or None


def allows_unauthenticated_agent_file_access(request: Request) -> bool:
    if request.method.upper() != "GET":
        return False
    parsed = parse_agent_file_access_path(request.url.path)
    if parsed is None:
        return False
    event_id, file_id = parsed
    token = request_agent_file_access_token(request)
    if token is None:
        return False
    return verify_agent_file_access_token(token, event_id, file_id)
