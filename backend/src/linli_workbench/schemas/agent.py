from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class AgentCatalogItem(BaseModel):
    id: str
    name: str
    role: str
    tag: str
    description: str | None = None
    status: Literal["online", "offline"]
    statusLabel: str
    selectable: bool = True
    qwenpaw_agent_id: str | None = Field(default=None, alias="qwenpawAgentId")

    model_config = {"populate_by_name": True}


class ManagerCatalogItem(AgentCatalogItem):
    pass


class AgentCatalogSyncResponse(BaseModel):
    synced: bool
    count: int | None = None
    synced_at: datetime | None = Field(default=None, alias="syncedAt")

    model_config = {"populate_by_name": True}
