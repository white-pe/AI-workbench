from __future__ import annotations

import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.orm import selectinload

from linli_workbench.core.config import get_settings
from linli_workbench.core.exceptions import AppError, NotFoundError
from linli_workbench.persistence.db import models as m
from linli_workbench.persistence.db.engine import get_async_session_factory
from linli_workbench.persistence.user_event_scope import event_visible_to_user
from linli_workbench.schemas.event_folder import (
    EventFolderCreate,
    EventFolderItem,
    EventFolderLayoutResponse,
    EventFolderOrderUpdate,
    EventFolderPatch,
)


class EventFolderService:
    def _validate_folder_name(self, name: str) -> str:
        trimmed = name.strip()
        if not trimmed:
            raise AppError("文件夹名称不能为空", status_code=422)
        if len(trimmed) > 80:
            raise AppError("文件夹名称不能超过 80 个字符", status_code=422)
        return trimmed

    async def list_layout(self, user_id: int) -> EventFolderLayoutResponse:
        factory = get_async_session_factory()
        async with factory() as session:
            result = await session.execute(
                select(m.EventFolderRow)
                .where(m.EventFolderRow.user_id == user_id)
                .options(selectinload(m.EventFolderRow.items))
                .order_by(m.EventFolderRow.sort_order.asc(), m.EventFolderRow.created_at.asc())
            )
            folders = result.scalars().unique().all()
        return EventFolderLayoutResponse(
            folders=[
                EventFolderItem(
                    id=folder.id,
                    name=folder.name,
                    sortOrder=folder.sort_order,
                    eventIds=[item.event_id for item in folder.items],
                )
                for folder in folders
            ]
        )

    async def create_folder(self, user_id: int, body: EventFolderCreate) -> EventFolderItem:
        name = self._validate_folder_name(body.name)
        folder_id = f"fld-{uuid.uuid4().hex[:12]}"
        factory = get_async_session_factory()
        async with factory() as session:
            async with session.begin():
                max_order = (
                    await session.execute(
                        select(func.coalesce(func.max(m.EventFolderRow.sort_order), -1)).where(
                            m.EventFolderRow.user_id == user_id
                        )
                    )
                ).scalar_one()
                row = m.EventFolderRow(
                    id=folder_id,
                    user_id=user_id,
                    name=name,
                    sort_order=int(max_order) + 1,
                )
                session.add(row)
        return EventFolderItem(id=folder_id, name=name, sortOrder=int(max_order) + 1, eventIds=[])

    async def rename_folder(self, user_id: int, folder_id: str, body: EventFolderPatch) -> EventFolderItem:
        name = self._validate_folder_name(body.name)
        factory = get_async_session_factory()
        async with factory() as session:
            async with session.begin():
                folder = await session.get(m.EventFolderRow, folder_id)
                if folder is None or folder.user_id != user_id:
                    raise NotFoundError("文件夹不存在")
                folder.name = name
                sort_order = folder.sort_order
                event_ids = [
                    row[0]
                    for row in (
                        await session.execute(
                            select(m.EventFolderItemRow.event_id).where(
                                m.EventFolderItemRow.folder_id == folder_id
                            )
                        )
                    ).all()
                ]
        return EventFolderItem(id=folder_id, name=name, sortOrder=sort_order, eventIds=event_ids)

    async def delete_folder(self, user_id: int, folder_id: str) -> None:
        factory = get_async_session_factory()
        async with factory() as session:
            async with session.begin():
                folder = await session.get(m.EventFolderRow, folder_id)
                if folder is None or folder.user_id != user_id:
                    raise NotFoundError("文件夹不存在")
                await session.delete(folder)

    async def reorder_folders(self, user_id: int, body: EventFolderOrderUpdate) -> EventFolderLayoutResponse:
        ordered_ids = body.ordered_ids
        factory = get_async_session_factory()
        async with factory() as session:
            async with session.begin():
                result = await session.execute(
                    select(m.EventFolderRow).where(m.EventFolderRow.user_id == user_id)
                )
                existing = {row.id: row for row in result.scalars().all()}
                if set(ordered_ids) != set(existing.keys()):
                    raise AppError("文件夹排序列表与当前文件夹不一致", status_code=422)
                for index, folder_id in enumerate(ordered_ids):
                    existing[folder_id].sort_order = index
        return await self.list_layout(user_id)

    async def _require_visible_event(self, session, user_id: int, event_id: str) -> m.EventRow:
        event = await session.get(m.EventRow, event_id)
        if event is None or event.guide_draft:
            raise NotFoundError(f"事件 {event_id} 不存在")
        participant_result = await session.execute(
            select(m.EventParticipantRow.user_id).where(
                m.EventParticipantRow.event_id == event_id
            )
        )
        participant_ids = [int(row[0]) for row in participant_result.all()]
        settings = get_settings()
        if not event_visible_to_user(
            event.created_by_user_id,
            user_id,
            default_user_id=settings.default_user_id,
            participant_user_ids=participant_ids,
        ):
            raise NotFoundError(f"事件 {event_id} 不存在")
        return event

    async def assign_event_folder(
        self,
        user_id: int,
        event_id: str,
        *,
        folder_id: str | None,
    ) -> None:
        factory = get_async_session_factory()
        async with factory() as session:
            async with session.begin():
                await self._require_visible_event(session, user_id, event_id)
                await session.execute(
                    delete(m.EventFolderItemRow).where(
                        m.EventFolderItemRow.event_id == event_id,
                        m.EventFolderItemRow.user_id == user_id,
                    )
                )
                if folder_id is None:
                    return
                folder = await session.get(m.EventFolderRow, folder_id)
                if folder is None or folder.user_id != user_id:
                    raise NotFoundError("文件夹不存在")
                session.add(
                    m.EventFolderItemRow(
                        event_id=event_id,
                        folder_id=folder_id,
                        user_id=user_id,
                    )
                )

    async def folder_ids_for_events(self, user_id: int, event_ids: list[str]) -> dict[str, str]:
        if not event_ids:
            return {}
        factory = get_async_session_factory()
        async with factory() as session:
            result = await session.execute(
                select(m.EventFolderItemRow.event_id, m.EventFolderItemRow.folder_id).where(
                    m.EventFolderItemRow.user_id == user_id,
                    m.EventFolderItemRow.event_id.in_(event_ids),
                )
            )
            return {row[0]: row[1] for row in result.all()}
