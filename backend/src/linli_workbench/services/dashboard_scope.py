from __future__ import annotations

from linli_workbench.core.request_context import get_current_user_id
from linli_workbench.persistence.memory_store import MemoryStore
from linli_workbench.schemas.workbench import EventSummary


def list_dashboard_scope_summaries(store: MemoryStore) -> list[EventSummary]:
    """Summaries visible on the dashboard (excludes guide drafts)."""
    user_id = get_current_user_id()
    return store.list_summaries(viewer_user_id=user_id)
