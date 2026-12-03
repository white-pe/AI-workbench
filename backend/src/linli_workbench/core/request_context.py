from __future__ import annotations

from contextvars import ContextVar
from typing import Mapping
from urllib.parse import unquote

_current_user_key: ContextVar[str | None] = ContextVar("current_user_key", default=None)
_current_user_id: ContextVar[int | None] = ContextVar("current_user_id", default=None)
_current_user_display_name: ContextVar[str | None] = ContextVar(
    "current_user_display_name", default=None
)


def set_current_user(
    user_key: str | None, user_id: int | None, display_name: str | None = None
) -> None:
    _current_user_key.set(user_key)
    _current_user_id.set(user_id)
    _current_user_display_name.set(display_name)


def get_current_user_key() -> str:
    key = _current_user_key.get()
    user_id = _current_user_id.get()
    if key is not None:
        return key
    if user_id is not None:
        return str(user_id)
    return ""


def get_current_user_id() -> int | None:
    return _current_user_id.get()


def get_current_user_display_name() -> str | None:
    return _current_user_display_name.get()


def parse_user_id(raw: str | None) -> int | None:
    if raw is None:
        return None
    candidate = raw.strip()
    if not candidate:
        return None
    if not candidate.isdigit():
        return None
    return int(candidate)


def parse_user_display_name(raw: str | None) -> str | None:
    if raw is None:
        return None
    try:
        candidate = unquote(raw).strip()
    except Exception:
        candidate = raw.strip()
    if not candidate:
        return None
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in candidate):
        return None
    return candidate[:64]


def resolve_user_from_headers(
    headers: Mapping[str, str],
) -> tuple[str | None, int | None, str | None]:
    raw_user = (headers.get("X-Linli-User-Id") or headers.get("x-linli-user-id") or "").strip()
    user_id = parse_user_id(raw_user)
    if user_id is None:
        return None, None, None
    raw_name = (
        headers.get("X-Linli-User-Nickname")
        or headers.get("x-linli-user-nickname")
        or ""
    )
    return str(user_id), user_id, parse_user_display_name(raw_name)
