from __future__ import annotations

from fastapi import APIRouter, Query

from linli_workbench.core.exceptions import AppError
from linli_workbench.core.request_context import get_current_user_id
from linli_workbench.persistence.db import models as m
from linli_workbench.persistence.db.engine import get_async_session_factory
from linli_workbench.schemas.notification import UserSettingsPatch, UserSettingsView
from linli_workbench.schemas.user import UserListResponse
from linli_workbench.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["users"])


def _require_user_id() -> int:
    user_id = get_current_user_id()
    if user_id is None:
        raise AppError("缺少用户身份，请传 X-Linli-User-Id（数值）", status_code=401)
    return user_id


def _settings_view(
    user_id: int,
    user: m.SysUserRow | None,
    settings: m.UserSettingsRow | None,
) -> UserSettingsView:
    return UserSettingsView(
        userId=user.user_id if user else user_id,
        nickName=(user.nick_name if user else None),
        email=(user.email if user else None),
        tenantId=(user.tenant_id if user else None),
        deptId=(user.dept_id if user else None),
        notifyEmailEnabled=bool(settings.notify_email_enabled) if settings else False,
        notifyCollabEmailEnabled=bool(settings.notify_collab_email_enabled) if settings else False,
        notifyWebEnabled=bool(settings.notify_web_enabled) if settings else True,
    )


@router.get("", response_model=UserListResponse, response_model_by_alias=True)
async def list_users(
    q: str | None = Query(default=None, max_length=64),
    dept_id: int | None = Query(default=None, alias="deptId"),
    limit: int = Query(default=50, ge=1, le=100),
) -> UserListResponse:
    items = await UserService().list_users(q=q, dept_id=dept_id, limit=limit)
    return UserListResponse(items=items)


@router.get("/me", response_model=UserSettingsView, response_model_by_alias=True)
async def get_me() -> UserSettingsView:
    user_id = _require_user_id()
    factory = get_async_session_factory()
    async with factory() as session:
        user = await session.get(m.SysUserRow, user_id)
        settings = await session.get(m.UserSettingsRow, user_id)
    return _settings_view(user_id, user, settings)


@router.patch("/me/settings", response_model=UserSettingsView, response_model_by_alias=True)
async def patch_me_settings(body: UserSettingsPatch) -> UserSettingsView:
    user_id = _require_user_id()
    factory = get_async_session_factory()
    async with factory() as session:
        async with session.begin():
            settings = await session.get(m.UserSettingsRow, user_id)
            if settings is None:
                settings = m.UserSettingsRow(
                    user_id=user_id,
                    notify_email_enabled=False,
                    notify_collab_email_enabled=False,
                    notify_web_enabled=True,
                )
                session.add(settings)
            if body.notify_email_enabled is not None:
                settings.notify_email_enabled = body.notify_email_enabled
            if body.notify_collab_email_enabled is not None:
                settings.notify_collab_email_enabled = body.notify_collab_email_enabled
            if body.notify_web_enabled is not None:
                settings.notify_web_enabled = body.notify_web_enabled
            user = await session.get(m.SysUserRow, user_id)
    return _settings_view(user_id, user, settings)
