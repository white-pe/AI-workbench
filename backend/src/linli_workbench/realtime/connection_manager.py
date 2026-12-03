"""Backward-compatible re-exports; prefer realtime.hub."""

from linli_workbench.realtime.hub import RealtimeHub, get_realtime_hub

ConnectionManager = RealtimeHub
get_ws_manager = get_realtime_hub

__all__ = ["ConnectionManager", "RealtimeHub", "get_realtime_hub", "get_ws_manager"]
