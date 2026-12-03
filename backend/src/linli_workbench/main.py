from __future__ import annotations
import argparse
import os
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from linli_workbench.api.deps import require_user_id
from linli_workbench.api.v1 import (
    agents,
    browser_screenshots,
    dashboard,
    data_sources,
    event_folders,
    events,
    files,
    health,
    human_confirmations,
    managers,
    notifications,
    observability,
    stream,
    users,
    workbench_meta,
    workflows,
)
from linli_workbench.core.aibridge_auth import (
    aibridge_key_required,
    is_health_path,
    validate_aibridge_key,
)
from linli_workbench.services.agent_file_access_token import (
    allows_unauthenticated_agent_file_access,
)
from linli_workbench.core.config import bootstrap_linli_env, get_settings, require_agent_backend_configured
from linli_workbench.core.data_bootstrap import bootstrap_agentscope_catalog, bootstrap_managers_catalog
from linli_workbench.core.exceptions import AppError
from linli_workbench.core.request_context import (
    resolve_user_from_headers,
    set_current_user,
)
from linli_workbench.observability.context import bind_context
from linli_workbench.observability.logging import configure_logging
from linli_workbench.persistence.memory_store import (
    get_store,
    require_mysql_event_storage,
)
from linli_workbench.services.agent_catalog_sync_scheduler import (
    AgentCatalogSyncScheduler,
)
from linli_workbench.services.agent_catalog_sync_service import AgentCatalogSyncService
from linli_workbench.services.file_cache_sweep_scheduler import FileCacheSweepScheduler
from linli_workbench.services.workflow_recovery_service import WorkflowRecoveryService


def _running_under_pytest() -> bool:
    return os.environ.get("LINLI_UNDER_PYTEST") == "1"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    require_agent_backend_configured(settings)
    require_mysql_event_storage()
    bootstrap_managers_catalog()
    if settings.agent_backend == "agentscope":
        bootstrap_agentscope_catalog()
    scheduler: AgentCatalogSyncScheduler | None = None
    cache_sweep_scheduler: FileCacheSweepScheduler | None = None
    if not _running_under_pytest():
        if settings.qwenpaw_enabled:
            sync_service = AgentCatalogSyncService()
            await sync_service.sync_from_copaw()
            scheduler = AgentCatalogSyncScheduler(sync_service)
            await scheduler.start()
        cache_sweep_scheduler = FileCacheSweepScheduler()
        await cache_sweep_scheduler.start()
    get_store()
    if not _running_under_pytest():
        await WorkflowRecoveryService().recover_unfinished_workflows()
    yield
    if cache_sweep_scheduler is not None:
        await cache_sweep_scheduler.stop()
    if scheduler is not None:
        await scheduler.stop()
    from linli_workbench.persistence.db.engine import dispose_all_loop_engines

    await dispose_all_loop_engines()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(structured=settings.structured_logs_enabled)
    app = FastAPI(title=settings.app_name, lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def require_aibridge_key(request: Request, call_next):
        if aibridge_key_required() and not is_health_path(request.url.path):
            if allows_unauthenticated_agent_file_access(request):
                return await call_next(request)
            if not validate_aibridge_key(request.headers):
                return JSONResponse(
                    status_code=403,
                    content={"detail": "无效的桥接密钥"},
                )
        return await call_next(request)

    @app.middleware("http")
    async def bind_request_user(request: Request, call_next):
        user_key, user_id, display_name = resolve_user_from_headers(request.headers)
        set_current_user(user_key, user_id, display_name)
        with bind_context(userId=user_id):
            return await call_next(request)

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code, content={"detail": exc.message}
        )

    app.include_router(health.router, prefix=settings.api_prefix)
    app.include_router(events.agent_business_router, prefix=settings.api_prefix)

    protected = APIRouter(dependencies=[Depends(require_user_id)])
    protected.include_router(dashboard.router)
    protected.include_router(agents.router)
    protected.include_router(managers.router)
    protected.include_router(events.router)
    protected.include_router(browser_screenshots.router)
    protected.include_router(event_folders.router)
    protected.include_router(workflows.router)
    protected.include_router(files.router)
    app.include_router(files.agent_file_access_router, prefix=settings.api_prefix)
    protected.include_router(human_confirmations.router)
    protected.include_router(notifications.router)
    protected.include_router(observability.router)
    protected.include_router(data_sources.router)
    protected.include_router(workbench_meta.router)
    protected.include_router(users.router)
    protected.include_router(stream.router)
    app.include_router(protected, prefix=settings.api_prefix)

    return app


def _parse_cli_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="麟鲤 AI 工作台后端")
    parser.add_argument(
        "--env",
        choices=["dev", "development", "prod", "production"],
        default=None,
        help="运行环境：dev 加载 .env.development，prod 加载 .env.production（默认 dev）",
    )
    parser.add_argument("--host", default="0.0.0.0", help="监听地址")
    parser.add_argument("--port", type=int, default=9001, help="监听端口")
    parser.add_argument(
        "--reload",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="开发热重载（默认开启）",
    )
    return parser.parse_args(argv)


def run(argv: list[str] | None = None) -> None:
    import uvicorn

    args = _parse_cli_args(argv)
    bootstrap_linli_env(args.env)
    get_settings.cache_clear()
    bootstrap_managers_catalog()

    uvicorn.run(
        "linli_workbench.main:create_app",
        factory=True,
        host=args.host,
        port=args.port,
        reload=args.reload,
    )


if __name__ == "__main__":
    run()
