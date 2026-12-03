from __future__ import annotations

import logging
from dataclasses import dataclass

from linli_workbench.persistence.db import models as m
from linli_workbench.persistence.db.engine import get_async_session_factory

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class UserCatalogEntitlement:
    agent_ids: list[str] | None
    manager_ids: list[str] | None


def _parse_id_list(raw: object) -> list[str] | None:
    if raw is None:
        return None
    if not isinstance(raw, list):
        logger.warning(
            "invalid catalog entitlement id list: expected array, got %s",
            type(raw).__name__,
        )
        return None
    result: list[str] = []
    for item in raw:
        if not isinstance(item, str) or not item.strip():
            logger.warning("invalid catalog entitlement id list element: %r", item)
            return None
        result.append(item.strip())
    return result


class CatalogEntitlementService:
    async def get_user_catalog_entitlement(self, user_id: int) -> UserCatalogEntitlement | None:
        factory = get_async_session_factory()
        async with factory() as session:
            row = await session.get(m.UserCatalogEntitlementRow, user_id)
        if row is None:
            return None
        return UserCatalogEntitlement(
            agent_ids=_parse_id_list(row.agent_ids),
            manager_ids=_parse_id_list(row.manager_ids),
        )

    async def allowed_agent_ids(self, user_id: int) -> set[str] | None:
        entitlement = await self.get_user_catalog_entitlement(user_id)
        if entitlement is None or entitlement.agent_ids is None:
            return None
        return set(entitlement.agent_ids)

    async def allowed_manager_ids(self, user_id: int) -> set[str] | None:
        entitlement = await self.get_user_catalog_entitlement(user_id)
        if entitlement is None or entitlement.manager_ids is None:
            return None
        return set(entitlement.manager_ids)
