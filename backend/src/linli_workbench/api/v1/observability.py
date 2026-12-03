from __future__ import annotations

from fastapi import APIRouter, Query

from linli_workbench.observability.metrics import alerts, metrics
from linli_workbench.realtime.hub import get_realtime_hub

router = APIRouter(prefix="/workbench/observability", tags=["observability"])


@router.get("/snapshot")
async def observability_snapshot(
    alert_limit: int = Query(default=50, ge=1, le=200),
) -> dict:
    hub = get_realtime_hub()
    return {
        "metrics": metrics.snapshot(),
        "alerts": alerts.snapshot(limit=alert_limit),
        "sse": hub.connection_snapshot(),
    }
