from __future__ import annotations

from datetime import datetime

API_DATETIME_FMT = "%Y-%m-%d %H:%M"


def api_str_to_dt(value: str | None) -> datetime | None:
    if not value or not str(value).strip():
        return None
    text = str(value).strip()
    try:
        return datetime.strptime(text, API_DATETIME_FMT)
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(text[:19], fmt)
        except ValueError:
            continue
    return None


def api_str_to_dt_required(value: str, *, fallback: datetime | None = None) -> datetime:
    parsed = api_str_to_dt(value)
    if parsed is not None:
        return parsed
    if fallback is not None:
        return fallback
    return datetime.now().replace(second=0, microsecond=0)


def dt_to_api_str(value: datetime | None) -> str:
    if value is None:
        return datetime.now().strftime(API_DATETIME_FMT)
    if value.tzinfo is not None:
        value = value.astimezone().replace(tzinfo=None)
    return value.strftime(API_DATETIME_FMT)
