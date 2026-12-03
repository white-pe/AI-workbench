from __future__ import annotations

from fastapi import APIRouter

from linli_workbench.core.exceptions import AppError
from linli_workbench.core.request_context import get_current_user_id
from linli_workbench.schemas.event_folder import (
    EventFolderCreate,
    EventFolderItem,
    EventFolderLayoutResponse,
    EventFolderOrderUpdate,
    EventFolderPatch,
)
from linli_workbench.services.event_folder_service import EventFolderService

router = APIRouter(prefix="/event-folders", tags=["event-folders"])


def _require_user_id() -> int:
    user_id = get_current_user_id()
    if user_id is None:
        raise AppError("缺少用户身份，请传 X-Linli-User-Id（数值）", status_code=401)
    return user_id


@router.get("", response_model=EventFolderLayoutResponse, response_model_by_alias=True)
async def list_event_folders() -> EventFolderLayoutResponse:
    return await EventFolderService().list_layout(_require_user_id())


@router.post("", response_model=EventFolderItem, status_code=201, response_model_by_alias=True)
async def create_event_folder(body: EventFolderCreate) -> EventFolderItem:
    return await EventFolderService().create_folder(_require_user_id(), body)


@router.put("/order", response_model=EventFolderLayoutResponse, response_model_by_alias=True)
async def reorder_event_folders(body: EventFolderOrderUpdate) -> EventFolderLayoutResponse:
    return await EventFolderService().reorder_folders(_require_user_id(), body)


@router.patch("/{folder_id}", response_model=EventFolderItem, response_model_by_alias=True)
async def patch_event_folder(folder_id: str, body: EventFolderPatch) -> EventFolderItem:
    return await EventFolderService().rename_folder(_require_user_id(), folder_id, body)


@router.delete("/{folder_id}", status_code=204)
async def delete_event_folder(folder_id: str) -> None:
    await EventFolderService().delete_folder(_require_user_id(), folder_id)
