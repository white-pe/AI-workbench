from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from concurrent.futures import ThreadPoolExecutor
from typing import TypeVar

T = TypeVar("T")

_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="mysql-repo")


async def _run_isolated_in_thread(coro: Coroutine[object, object, T]) -> T:
    """One-shot loop in a worker thread: discard any stale pool, then dispose after use."""
    from linli_workbench.persistence.db.engine import dispose_engine

    await dispose_engine()
    try:
        return await coro
    finally:
        await dispose_engine()


def _run_coro_in_thread(coro: Coroutine[object, object, T]) -> T:
    return asyncio.run(_run_isolated_in_thread(coro))


def run_async(coro: Coroutine[object, object, T]) -> T:
    """Run async repository code from sync code (e.g. sync EventService on a worker thread)."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return _run_coro_in_thread(coro)

    future = _executor.submit(_run_coro_in_thread, coro)
    return future.result()
