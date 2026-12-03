from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import APIRouter
from linli_workbench.core.request_context import get_current_user_id
from linli_workbench.realtime.hub import get_realtime_hub, sse_data_line, sse_keepalive_line
from linli_workbench.services.event_access import require_visible_core_async
from sse_starlette.sse import EventSourceResponse

router = APIRouter(tags=["stream"])


async def _iter_sse(envelope_stream: AsyncIterator[dict]) -> AsyncIterator[dict[str, str]]:
    async for item in envelope_stream:
        if item.get("_keepalive"):
            yield sse_keepalive_line()
        else:
            yield sse_data_line(item)


@router.get("/events/{event_id}/stream")
async def stream_event(event_id: str) -> EventSourceResponse:
    await require_visible_core_async(event_id)

    async def generate() -> AsyncIterator[dict[str, str]]:
        hub = get_realtime_hub()
        async for line in _iter_sse(hub.subscribe_event(event_id)):
            yield line

    return EventSourceResponse(generate())


@router.get("/users/me/notifications/stream")
async def stream_user_notifications() -> EventSourceResponse:
    user_id = get_current_user_id()
    if user_id is None:
        from linli_workbench.core.exceptions import AppError

        raise AppError("缺少用户身份，请传 X-Linli-User-Id（数值）", status_code=401)
    user_key = str(user_id)

    async def generate() -> AsyncIterator[dict[str, str]]:
        hub = get_realtime_hub()
        async for line in _iter_sse(hub.subscribe_user(user_key)):
            yield line

    return EventSourceResponse(generate())
