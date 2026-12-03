from __future__ import annotations

from sqlalchemy import ColumnElement, and_, exists, or_, select

from linli_workbench.persistence.db import models as m


def event_visible_to_user(
    created_by_user_id: int | None,
    user_id: int,
    *,
    default_user_id: int,
    participant_user_ids: list[int] | None = None,
) -> bool:
    if created_by_user_id == user_id:
        return True
    if participant_user_ids and user_id in participant_user_ids:
        return True
    return created_by_user_id is None and user_id == default_user_id


def sqlalchemy_event_visible_filter(
    user_id: int,
    *,
    default_user_id: int,
) -> ColumnElement[bool]:
    participant_exists = exists(
        select(1).where(
            m.EventParticipantRow.event_id == m.EventRow.id,
            m.EventParticipantRow.user_id == user_id,
        )
    )
    return or_(
        m.EventRow.created_by_user_id == user_id,
        participant_exists,
        and_(m.EventRow.created_by_user_id.is_(None), user_id == default_user_id),
    )
