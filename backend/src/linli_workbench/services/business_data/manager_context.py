from __future__ import annotations

from linli_workbench.core.exceptions import AppError
from linli_workbench.core.request_context import get_current_user_id
from linli_workbench.persistence.records import EventRecord


def resolve_user_id_for_business_data(record: EventRecord) -> tuple[int, str]:
    """Resolve user for data-source ACL when planning runs off the HTTP request context."""
    ctx_user_id = get_current_user_id()
    if ctx_user_id is not None:
        return ctx_user_id, "request_context"
    if record.created_by_user_id is not None:
        return record.created_by_user_id, "event_owner"
    raise AppError("缺少用户身份，请传 X-Linli-User-Id（数值）", status_code=401)
