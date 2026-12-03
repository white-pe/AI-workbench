from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Iterator

_context: ContextVar[dict[str, Any]] = ContextVar("linli_observability_context", default={})


def current_context() -> dict[str, Any]:
    return dict(_context.get())


@contextmanager
def bind_context(**values: Any) -> Iterator[None]:
    clean = {key: value for key, value in values.items() if value is not None}
    merged = {**_context.get(), **clean}
    token = _context.set(merged)
    try:
        yield
    finally:
        _context.reset(token)


def set_context(**values: Any) -> None:
    clean = {key: value for key, value in values.items() if value is not None}
    _context.set({**_context.get(), **clean})
