from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from linli_workbench.core.exceptions import AppError
from linli_workbench.core.request_context import get_current_user_id
from linli_workbench.persistence.db import models as m
from linli_workbench.persistence.db.datetime_codec import dt_to_api_str
from linli_workbench.persistence.db.engine import get_async_session_factory
from linli_workbench.schemas.notification import NotificationItem, NotificationListResponse

router = APIRouter(prefix="/notifications", tags=["notifications"])


def _require_user_id() -> int:
    user_id = get_current_user_id()
    if user_id is None:
        raise AppError("缺少用户身份，请传 X-Linli-User-Id（数值）", status_code=401)
    return user_id


@router.get("", response_model=NotificationListResponse, response_model_by_alias=True)
async def list_notifications(
    unread_only: bool = Query(default=False, alias="unreadOnly"),
    limit: int = Query(default=50, ge=1, le=200),
) -> NotificationListResponse:
    user_id = _require_user_id()
    factory = get_async_session_factory()
    async with factory() as session:
        stmt = (
            select(m.NotificationRow)
            .where(m.NotificationRow.user_id == user_id)
            .order_by(m.NotificationRow.created_at.desc())
            .limit(limit)
        )
        if unread_only:
            stmt = stmt.where(m.NotificationRow.read_at.is_(None))
        rows = (await session.execute(stmt)).scalars().all()
        unread_count = int(
            (
                await session.execute(
                    select(func.count())
                    .select_from(m.NotificationRow)
                    .where(m.NotificationRow.user_id == user_id, m.NotificationRow.read_at.is_(None))
                )
            ).scalar_one()
        )
    return NotificationListResponse(
        unreadCount=unread_count,
        items=[
            NotificationItem(
                id=row.id,
                eventId=row.event_id,
                pendingActionId=row.pending_action_id,
                kind=row.kind,
                title=row.title,
                summary=row.summary,
                emailStatus=row.email_status,
                read=row.read_at is not None,
                createdAt=dt_to_api_str(row.created_at),
                readAt=dt_to_api_str(row.read_at) if row.read_at else None,
            )
            for row in rows
        ],
    )


@router.patch("/{notification_id}/read", response_model=NotificationItem, response_model_by_alias=True)
async def mark_notification_read(notification_id: str) -> NotificationItem:
    user_id = _require_user_id()
    factory = get_async_session_factory()
    async with factory() as session:
        async with session.begin():
            row = await session.get(m.NotificationRow, notification_id)
            if row is None or row.user_id != user_id:
                raise AppError("通知不存在", status_code=404)
            if row.read_at is None:
                row.read_at = datetime.now()
    return NotificationItem(
        id=row.id,
        eventId=row.event_id,
        pendingActionId=row.pending_action_id,
        kind=row.kind,
        title=row.title,
        summary=row.summary,
        emailStatus=row.email_status,
        read=True,
        createdAt=dt_to_api_str(row.created_at),
        readAt=dt_to_api_str(row.read_at) if row.read_at else None,
    )


@router.post("/read-all")
async def read_all_notifications() -> dict[str, int]:
    user_id = _require_user_id()
    factory = get_async_session_factory()
    count = 0
    async with factory() as session:
        async with session.begin():
            rows = (
                await session.execute(
                    select(m.NotificationRow).where(
                        m.NotificationRow.user_id == user_id, m.NotificationRow.read_at.is_(None)
                    )
                )
            ).scalars().all()
            for row in rows:
                row.read_at = datetime.now()
                count += 1
    return {"updated": count}
