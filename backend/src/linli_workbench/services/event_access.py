from __future__ import annotations

from linli_workbench.core.config import get_settings
from linli_workbench.core.exceptions import AppError, NotFoundError
from linli_workbench.core.request_context import get_current_user_id
from linli_workbench.persistence.memory_store import MemoryStore, get_store
from linli_workbench.persistence.records import EventRecord
from linli_workbench.persistence.user_event_scope import event_visible_to_user


def is_event_visible(record: EventRecord, user_id: int) -> bool:
    settings = get_settings()
    return event_visible_to_user(
        record.created_by_user_id,
        user_id,
        default_user_id=settings.default_user_id,
        participant_user_ids=record.participant_user_ids,
    )


async def require_visible_core_async(
    event_id: str,
    *,
    store: MemoryStore | None = None,
) -> EventRecord:
    memory = store or get_store()
    record = await memory.require_core_async(event_id)
    user_id = get_current_user_id()
    if user_id is None:
        return record
    if not is_event_visible(record, user_id):
        raise NotFoundError(f"事件 {event_id} 不存在")
    return record


async def require_visible_async(
    event_id: str,
    *,
    store: MemoryStore | None = None,
) -> EventRecord:
    memory = store or get_store()
    record = await memory.require_async(event_id)
    user_id = get_current_user_id()
    if user_id is None:
        return record
    if not is_event_visible(record, user_id):
        raise NotFoundError(f"事件 {event_id} 不存在")
    return record


def require_event_owner(record: EventRecord) -> None:
    user_id = get_current_user_id()
    if user_id is None:
        return
    if record.created_by_user_id != user_id:
        raise AppError("仅任务创建者可执行此操作", status_code=403)
