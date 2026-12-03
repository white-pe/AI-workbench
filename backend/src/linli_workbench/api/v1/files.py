from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from fastapi.responses import RedirectResponse

from linli_workbench.api.deps import require_user_or_agent_file_token
from linli_workbench.schemas.workbench import FileItem, ScreenshotAccessEntry, StagedFilesCommit, TextFilePreview
from linli_workbench.services.event_access import require_visible_async
from linli_workbench.services.file_access_service import FileAccessInline, resolve_file_access
from linli_workbench.services.file_service import get_file_service
from linli_workbench.services.file_views import file_item_for_api, screenshot_access_entries_for_api

router = APIRouter(prefix="/events", tags=["files"])
agent_file_access_router = APIRouter(prefix="/events", tags=["files"])


def _inline_response(
    result: FileAccessInline,
    *,
    disposition: str,
) -> Response:
    encoded_name = quote(result.filename)
    return Response(
        content=result.content,
        media_type=result.media_type,
        headers={
            "Cache-Control": "private, max-age=60",
            "Content-Disposition": f"{disposition}; filename*=UTF-8''{encoded_name}",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{event_id}/files", response_model=list[FileItem])
async def list_files(event_id: str) -> list[FileItem]:
    return get_file_service().list_files(event_id)


@router.get("/{event_id}/files/access")
async def access_file_by_ref(
    event_id: str,
    artifact_ref: str | None = Query(default=None, alias="artifactRef"),
    path: str | None = Query(default=None),
    disposition: str = Query(default="inline"),
) -> Response:
    result = await resolve_file_access(
        event_id,
        artifact_ref=artifact_ref,
        path=path,
    )
    if result.kind == "redirect":
        return RedirectResponse(url=result.url, status_code=302)
    disp = "attachment" if disposition == "attachment" else "inline"
    return _inline_response(result, disposition=disp)


@router.get("/{event_id}/files/staged", response_model=list[FileItem])
async def list_staged_files(event_id: str) -> list[FileItem]:
    return await get_file_service().list_staged_files_async(event_id)


@router.post("/{event_id}/files", response_model=FileItem, status_code=201)
async def upload_file(event_id: str, file: UploadFile = File(...)) -> FileItem:
    content = await file.read()
    name = file.filename or "upload.bin"
    item = await get_file_service().upload(event_id, name, content, file.content_type)
    return file_item_for_api(event_id, item)


@router.post("/{event_id}/files/staged", response_model=FileItem, status_code=201)
async def upload_staged_file(event_id: str, file: UploadFile = File(...)) -> FileItem:
    content = await file.read()
    name = file.filename or "upload.bin"
    return await get_file_service().upload_staged(event_id, name, content, file.content_type)


@router.post("/{event_id}/files/commit", response_model=list[FileItem])
async def commit_staged_files(event_id: str, body: StagedFilesCommit) -> list[FileItem]:
    items = await get_file_service().commit_staged(event_id, body.file_ids)
    return [file_item_for_api(event_id, item) for item in items]


@router.delete("/{event_id}/files/staged/{file_id}", status_code=204)
async def delete_staged_file(event_id: str, file_id: str) -> None:
    await get_file_service().delete_staged(event_id, file_id)


@router.get("/{event_id}/files/screenshot-access", response_model=list[ScreenshotAccessEntry])
async def list_screenshot_access(event_id: str) -> list[ScreenshotAccessEntry]:
    record = await require_visible_async(event_id)
    return screenshot_access_entries_for_api(event_id, record.files)


@agent_file_access_router.get("/{event_id}/files/{file_id}/access")
async def access_file_by_id(
    event_id: str,
    file_id: str,
    disposition: str = Query(default="inline"),
    _: None = Depends(require_user_or_agent_file_token),
) -> Response:
    result = await resolve_file_access(event_id, file_id=file_id)
    if result.kind == "redirect":
        return RedirectResponse(url=result.url, status_code=302)
    disp = "attachment" if disposition == "attachment" else "inline"
    return _inline_response(result, disposition=disp)


@router.get("/{event_id}/files/{file_id}/preview", response_model=None)
async def preview_file(event_id: str, file_id: str) -> Response | TextFilePreview:
    service = get_file_service()
    item = service.get_item(event_id, file_id)

    if service.is_pdf_previewable(item):
        result = await resolve_file_access(event_id, file_id=file_id)
        if result.kind == "redirect":
            return RedirectResponse(url=result.url, status_code=302)
        encoded_name = quote(result.filename)
        return Response(
            content=result.content,
            media_type="application/pdf",
            headers={"Content-Disposition": f"inline; filename*=UTF-8''{encoded_name}"},
        )

    if service.is_image_previewable(item):
        result = await resolve_file_access(event_id, file_id=file_id)
        if result.kind == "redirect":
            return RedirectResponse(url=result.url, status_code=302)
        encoded_name = quote(result.filename)
        return Response(
            content=result.content,
            media_type=result.media_type,
            headers={"Content-Disposition": f"inline; filename*=UTF-8''{encoded_name}"},
        )

    preview = await service.preview_text(event_id, file_id)
    return TextFilePreview(
        name=preview.item.name,
        mimeType=preview.media_type,
        content=preview.content,
    )


@router.get("/{event_id}/files/{file_id}/download")
async def download_file(event_id: str, file_id: str) -> Response:
    result = await resolve_file_access(event_id, file_id=file_id)
    if result.kind == "redirect":
        return RedirectResponse(url=result.url, status_code=302)
    return _inline_response(result, disposition="attachment")
