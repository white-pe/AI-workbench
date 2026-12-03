from __future__ import annotations

import asyncio
import logging

from linli_workbench.core.config import get_settings
from linli_workbench.services.file_cache_sweeper import sweep_local_file_cache

logger = logging.getLogger(__name__)


class FileCacheSweepScheduler:
    def __init__(self, *, interval_seconds: int | None = None) -> None:
        self.interval_seconds = (
            interval_seconds
            if interval_seconds is not None
            else get_settings().file_cache_sweep_interval_seconds
        )
        self._stopped = False
        self._lock = asyncio.Lock()
        self._task: asyncio.Task[None] | None = None

    def _should_run(self) -> bool:
        return self.interval_seconds > 0

    async def start(self) -> None:
        if not self._should_run():
            return
        self._stopped = False
        self._task = asyncio.create_task(self._run_loop(), name="file_cache_sweep")

    async def _run_loop(self) -> None:
        try:
            while not self._stopped:
                await asyncio.sleep(self.interval_seconds)
                if self._stopped:
                    break
                await self._tick()
        except asyncio.CancelledError:
            raise

    async def _tick(self) -> None:
        if self._lock.locked():
            return
        async with self._lock:
            try:
                await sweep_local_file_cache()
            except Exception:
                logger.exception("file cache sweep failed")

    async def stop(self) -> None:
        self._stopped = True
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
