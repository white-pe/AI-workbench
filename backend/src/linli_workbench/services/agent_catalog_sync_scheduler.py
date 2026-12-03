from __future__ import annotations

import asyncio
import logging

from linli_workbench.core.config import get_settings
from linli_workbench.services.agent_catalog_sync_service import AgentCatalogSyncService

logger = logging.getLogger(__name__)


class AgentCatalogSyncScheduler:
    def __init__(
        self,
        sync_service: AgentCatalogSyncService,
        *,
        interval_seconds: int | None = None,
    ) -> None:
        self.sync_service = sync_service
        self.interval_seconds = (
            interval_seconds
            if interval_seconds is not None
            else get_settings().agent_catalog_sync_interval_seconds
        )
        self._stopped = False
        self._lock = asyncio.Lock()
        self._task: asyncio.Task[None] | None = None

    def _should_run(self) -> bool:
        settings = get_settings()
        return settings.qwenpaw_enabled and self.interval_seconds > 0

    async def start(self) -> None:
        if not self._should_run():
            return
        self._stopped = False
        self._task = asyncio.create_task(self._run_loop(), name="agent_catalog_sync")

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
            logger.debug("CoPaw 智能体目录同步跳过：上一轮仍在进行")
            return
        async with self._lock:
            logger.info("CoPaw 智能体目录周期同步触发 interval=%ds", self.interval_seconds)
            count = await self.sync_service.sync_from_copaw()
            if count is None:
                logger.warning("CoPaw 智能体目录周期同步未更新本地目录")
            else:
                logger.info("CoPaw 智能体目录周期同步完成 count=%d", count)

    async def stop(self) -> None:
        self._stopped = True
        task = self._task
        if task is None:
            return
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        self._task = None
