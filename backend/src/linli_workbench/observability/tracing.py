from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator
from uuid import uuid4

from linli_workbench.observability.context import bind_context, current_context
from linli_workbench.observability.metrics import metrics

logger = logging.getLogger(__name__)


@asynccontextmanager
async def trace_span(name: str, **context: Any) -> AsyncIterator[None]:
    parent = current_context()
    trace_id = context.get("traceId") or parent.get("traceId") or uuid4().hex[:16]
    span_id = uuid4().hex[:12]
    merged = {"traceId": trace_id, "spanId": span_id, **context}
    started = time.perf_counter()
    with bind_context(**merged):
        logger.info("trace span started", extra={"span": name, **merged})
        try:
            yield
        except Exception:
            duration_ms = (time.perf_counter() - started) * 1000
            metrics.inc("trace.spans.total", span=name, status="failed")
            metrics.observe_ms("trace.span.duration_ms", duration_ms, span=name, status="failed")
            logger.exception(
                "trace span failed",
                extra={"span": name, "durationMs": round(duration_ms, 2), **merged},
            )
            raise
        else:
            duration_ms = (time.perf_counter() - started) * 1000
            metrics.inc("trace.spans.total", span=name, status="ok")
            metrics.observe_ms("trace.span.duration_ms", duration_ms, span=name, status="ok")
            logger.info(
                "trace span completed",
                extra={"span": name, "durationMs": round(duration_ms, 2), **merged},
            )
