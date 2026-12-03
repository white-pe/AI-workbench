from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class EventFolderItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    name: str
    sort_order: int = Field(alias="sortOrder")
    event_ids: list[str] = Field(default_factory=list, alias="eventIds")


class EventFolderLayoutResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    folders: list[EventFolderItem]


class EventFolderCreate(BaseModel):
    name: str


class EventFolderPatch(BaseModel):
    name: str


class EventFolderOrderUpdate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    ordered_ids: list[str] = Field(alias="orderedIds")


class EventFolderAssignment(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    folder_id: str | None = Field(default=None, alias="folderId")
