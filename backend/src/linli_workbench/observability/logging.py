from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

from linli_workbench.observability.context import current_context

_CONFIGURED = False

_FIELD_ALIASES = {
    "event_id": "eventId",
    "run_id": "runId",
    "node_id": "nodeId",
    "agent_id": "agentId",
    "user_id": "userId",
    "trace_id": "traceId",
    "span_id": "spanId",
    "duration_ms": "durationMs",
}

_RESERVED = set(logging.LogRecord("", 0, "", 0, "", (), None).__dict__)


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        payload.update(current_context())
        for key, value in record.__dict__.items():
            if key in _RESERVED or key.startswith("_"):
                continue
            payload[_FIELD_ALIASES.get(key, key)] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging(*, structured: bool = True, level: int = logging.INFO) -> None:
    global _CONFIGURED
    if _CONFIGURED:
        return
    root = logging.getLogger()
    root.setLevel(level)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLogFormatter() if structured else logging.Formatter(
        "%(asctime)s %(levelname)s [%(name)s] %(message)s"
    ))
    root.handlers.clear()
    root.addHandler(handler)
    _CONFIGURED = True
