from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from typing import Any

from linli_workbench.observability.metrics import alerts, metrics

logger = logging.getLogger(__name__)

_KEEPALIVE_SENTINEL = object()


class RealtimeHub:
    """SSE-oriented pub/sub hub keyed by event_id and user_key."""

    def __init__(self) -> None:
        self._event_rooms: dict[str, set[asyncio.Queue[Any]]] = {}
        self._user_rooms: dict[str, set[asyncio.Queue[Any]]] = {}

    def _envelope(self, message_type: str, payload: Any) -> dict[str, Any]:
        return {"type": message_type, "payload": payload}

    def _register(self, rooms: dict[str, set[asyncio.Queue[Any]]], key: str) -> asyncio.Queue[Any]:
        queue: asyncio.Queue[Any] = asyncio.Queue(maxsize=512)
        rooms.setdefault(key, set()).add(queue)
        return queue

    def _unregister(
        self,
        rooms: dict[str, set[asyncio.Queue[Any]]],
        key: str,
        queue: asyncio.Queue[Any],
    ) -> None:
        room = rooms.get(key)
        if room and queue in room:
            room.discard(queue)
        if room is not None and len(room) == 0:
            rooms.pop(key, None)

    def _update_connection_gauges(self) -> None:
        event_connections = sum(len(room) for room in self._event_rooms.values())
        user_connections = sum(len(room) for room in self._user_rooms.values())
        metrics.set_gauge("sse.connections.active", event_connections, scope="event")
        metrics.set_gauge("sse.connections.active", user_connections, scope="user")
        metrics.set_gauge("sse.connections.active", event_connections + user_connections, scope="all")

    def connection_snapshot(self) -> dict[str, int]:
        return {
            "eventRooms": len(self._event_rooms),
            "userRooms": len(self._user_rooms),
            "eventConnections": sum(len(room) for room in self._event_rooms.values()),
            "userConnections": sum(len(room) for room in self._user_rooms.values()),
        }

    async def subscribe_event(
        self,
        event_id: str,
        *,
        keepalive_seconds: float = 25.0,
    ) -> AsyncIterator[dict[str, Any]]:
        queue = self._register(self._event_rooms, event_id)
        metrics.inc("sse.connections.opened", scope="event")
        self._update_connection_gauges()
        try:
            while True:
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=keepalive_seconds)
                except asyncio.TimeoutError:
                    yield {"_keepalive": True}
                    continue
                if item is _KEEPALIVE_SENTINEL:
                    break
                yield item
        finally:
            self._unregister(self._event_rooms, event_id, queue)
            metrics.inc("sse.connections.closed", scope="event")
            self._update_connection_gauges()

    async def subscribe_user(
        self,
        user_key: str,
        *,
        keepalive_seconds: float = 25.0,
    ) -> AsyncIterator[dict[str, Any]]:
        queue = self._register(self._user_rooms, user_key)
        metrics.inc("sse.connections.opened", scope="user")
        self._update_connection_gauges()
        try:
            while True:
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=keepalive_seconds)
                except asyncio.TimeoutError:
                    yield {"_keepalive": True}
                    continue
                if item is _KEEPALIVE_SENTINEL:
                    break
                yield item
        finally:
            self._unregister(self._user_rooms, user_key, queue)
            metrics.inc("sse.connections.closed", scope="user")
            self._update_connection_gauges()

    async def broadcast(self, event_id: str, message_type: str, payload: Any) -> None:
        room = self._event_rooms.get(event_id, set())
        if not room:
            logger.warning(
                "Realtime broadcast skipped (no subscribers): event_id=%s type=%s",
                event_id,
                message_type,
            )
            return
        data = self._envelope(message_type, payload)
        dead: list[asyncio.Queue[Any]] = []
        for queue in room:
            try:
                queue.put_nowait(data)
            except asyncio.QueueFull:
                dead.append(queue)
                metrics.inc("sse.queue_full.total", scope="event", messageType=message_type)
                alerts.emit(
                    "sse_queue_full",
                    "事件 SSE 订阅队列已满，已移除连接",
                    eventId=event_id,
                    messageType=message_type,
                )
            except Exception:
                dead.append(queue)
        for queue in dead:
            self._unregister(self._event_rooms, event_id, queue)
        if dead:
            self._update_connection_gauges()

    async def broadcast_user(self, user_key: str, message_type: str, payload: Any) -> None:
        room = self._user_rooms.get(user_key, set())
        if not room:
            return
        data = self._envelope(message_type, payload)
        dead: list[asyncio.Queue[Any]] = []
        for queue in room:
            try:
                queue.put_nowait(data)
            except asyncio.QueueFull:
                dead.append(queue)
                metrics.inc("sse.queue_full.total", scope="user", messageType=message_type)
                alerts.emit(
                    "sse_queue_full",
                    "用户通知 SSE 订阅队列已满，已移除连接",
                    userId=user_key,
                    messageType=message_type,
                )
            except Exception:
                dead.append(queue)
        for queue in dead:
            self._unregister(self._user_rooms, user_key, queue)
        if dead:
            self._update_connection_gauges()


_hub: RealtimeHub | None = None


def get_realtime_hub() -> RealtimeHub:
    global _hub
    if _hub is None:
        _hub = RealtimeHub()
    return _hub


def sse_data_line(envelope: dict[str, Any]) -> dict[str, str]:
    """Map hub envelope to sse-starlette yield dict."""
    return {"data": json.dumps(envelope, ensure_ascii=False)}


def sse_keepalive_line() -> dict[str, str]:
    return {"comment": "ping"}
