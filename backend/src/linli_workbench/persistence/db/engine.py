from __future__ import annotations

import asyncio
import threading
import weakref
from collections.abc import AsyncGenerator
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from linli_workbench.core.config import get_settings

_thread_local = threading.local()
# uvicorn 主 loop 复用连接池；pytest 每测新建 loop，须及时 prune 已关闭 loop 的 pool
_loop_engines: dict[int, tuple[AsyncEngine, async_sessionmaker[AsyncSession], weakref.ref[Any]]] = {}


def _build_engine_pair() -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    settings = get_settings()
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is required")
    engine = create_async_engine(
        settings.database_url,
        pool_pre_ping=True,
        pool_recycle=3600,
        pool_size=5,
        max_overflow=10,
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    return engine, factory


def _dispose_engine_sync(engine: AsyncEngine, *, loop_closed: bool = False) -> None:
    """Close pool when the owning event loop is already gone (e.g. pytest teardown)."""

    if loop_closed:
        # asyncmy connections bind to their creating loop; async dispose after close raises.
        try:
            engine.sync_engine.dispose()
        except Exception:
            pass
        return

    async def _dispose() -> None:
        await engine.dispose()

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(_dispose())
        return

    with ThreadPoolExecutor(max_workers=1, thread_name_prefix="mysql-dispose") as pool:
        pool.submit(asyncio.run, _dispose()).result()


def _prune_stale_loop_engines() -> None:
    stale_keys: list[int] = []
    for key, (engine, _factory, loop_ref) in list(_loop_engines.items()):
        loop = loop_ref()
        if loop is None or loop.is_closed():
            stale_keys.append(key)
    for key in stale_keys:
        engine, _factory, _loop_ref = _loop_engines.pop(key)
        _dispose_engine_sync(engine, loop_closed=True)


def _ensure_thread_local_factory() -> async_sessionmaker[AsyncSession]:
    factory = getattr(_thread_local, "session_factory", None)
    if factory is not None:
        return factory
    engine, factory = _build_engine_pair()
    _thread_local.engine = engine
    _thread_local.session_factory = factory
    return factory


def get_async_session_factory() -> async_sessionmaker[AsyncSession]:
    _prune_stale_loop_engines()
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return _ensure_thread_local_factory()

    key = id(loop)
    cached = _loop_engines.get(key)
    if cached is not None:
        return cached[1]

    engine, factory = _build_engine_pair()
    _loop_engines[key] = (engine, factory, weakref.ref(loop))
    return factory


def init_engine() -> AsyncEngine:
    """Warm up pool on the current thread / loop."""
    get_async_session_factory()
    try:
        loop = asyncio.get_running_loop()
        return _loop_engines[id(loop)][0]
    except RuntimeError:
        engine = getattr(_thread_local, "engine")
        assert engine is not None
        return engine


async def dispose_engine() -> None:
    """Dispose engines for the current asyncio loop and sync-bridge thread-local."""
    disposed_ids: set[int] = set()
    try:
        cached = _loop_engines.pop(id(asyncio.get_running_loop()), None)
        if cached is not None:
            await cached[0].dispose()
            disposed_ids.add(id(cached[0]))
    except RuntimeError:
        pass

    engine: AsyncEngine | None = getattr(_thread_local, "engine", None)
    if engine is not None and id(engine) not in disposed_ids:
        await engine.dispose()
    _thread_local.engine = None
    _thread_local.session_factory = None


async def dispose_all_loop_engines() -> None:
    for engine, _factory, _loop_ref in list(_loop_engines.values()):
        await engine.dispose()
    _loop_engines.clear()
    await dispose_engine()


def dispose_all_loop_engines_sync() -> None:
    """Sync teardown for pytest / reset_store when the test event loop may already be closed."""
    _prune_stale_loop_engines()
    for engine, _factory, _loop_ref in list(_loop_engines.values()):
        _dispose_engine_sync(engine)
    _loop_engines.clear()
    engine: AsyncEngine | None = getattr(_thread_local, "engine", None)
    if engine is not None:
        _dispose_engine_sync(engine)
    _thread_local.engine = None
    _thread_local.session_factory = None


async def session_scope() -> AsyncGenerator[AsyncSession, None]:
    factory = get_async_session_factory()
    async with factory() as session:
        async with session.begin():
            yield session
