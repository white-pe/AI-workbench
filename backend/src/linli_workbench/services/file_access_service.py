from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Literal

from linli_workbench.core.config import get_settings
from linli_workbench.core.exceptions import AppError, NotFoundError
from linli_workbench.integrations.copaw_files import (
    fetch_bytes_from_local_path,
    fetch_bytes_from_url,
    normalize_workspace_path,
    workspace_path_from_artifact_ref,
)
from linli_workbench.persistence.file_blob_store import build_public_object_url, get_blob_store
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.workbench import FileItem
from linli_workbench.services.browser_screenshot_service import (
    SCREENSHOT_MEDIA_TYPES,
    browser_screenshot_path_candidates,
    normalize_browser_screenshot_path,
)
from linli_workbench.services import file_service as _file_service_module
from linli_workbench.services.event_access import require_visible_async
from linli_workbench.services.stream_part_refs import event_references_artifact_ref


@dataclass(frozen=True)
class FileAccessInline:
    kind: Literal["inline"] = "inline"
    content: bytes = b""
    media_type: str = "application/octet-stream"
    filename: str = "file"


@dataclass(frozen=True)
class FileAccessRedirect:
    kind: Literal["redirect"] = "redirect"
    url: str = ""
    expires_at: str | None = None


FileAccessResult = FileAccessInline | FileAccessRedirect


def _guess_media_type(filename: str, mime_type: str | None) -> str:
    if mime_type and mime_type.strip():
        return mime_type.split(";", 1)[0].strip()
    suffix = Path(filename).suffix.lower()
    if suffix in SCREENSHOT_MEDIA_TYPES:
        return SCREENSHOT_MEDIA_TYPES[suffix]
    return "application/octet-stream"


def _workspace_paths_to_try(local_path: str, *, screenshot: bool) -> list[str]:
    if screenshot:
        try:
            normalized, _ = normalize_browser_screenshot_path(local_path)
            return browser_screenshot_path_candidates(normalized)
        except AppError:
            return []
    try:
        return [normalize_workspace_path(local_path)]
    except AppError:
        return []


async def _read_workspace_inline(paths: list[str], filename: str, mime_type: str | None) -> FileAccessInline | None:
    for path in paths:
        try:
            content = await fetch_bytes_from_local_path(path)
        except Exception:
            continue
        name = filename or PurePosixPath(path).name
        return FileAccessInline(
            content=content,
            media_type=_guess_media_type(name, mime_type),
            filename=name,
        )
    return None


def _read_local_staging_inline(
    event_id: str,
    item: FileItem,
) -> FileAccessInline | None:
    blobs = get_blob_store()
    if not blobs.local_staging_exists(event_id, item.id):
        return None
    content = blobs.load(
        event_id,
        item.id,
        filename=item.name,
        object_key=item.objectKey,
        prefer_oss=False,
    )
    if content is None:
        return None
    return FileAccessInline(
        content=content,
        media_type=_guess_media_type(item.name, item.mimeType),
        filename=item.name,
    )


def _read_object_key_inline(event_id: str, item: FileItem) -> FileAccessInline | None:
    blobs = get_blob_store()
    content: bytes | None = None
    if item.objectKey:
        content = blobs.load_object(item.objectKey)
    if content is None:
        content = blobs.load(
            event_id,
            item.id,
            filename=item.name,
            object_key=item.objectKey,
        )
    if content is None:
        return None
    return FileAccessInline(
        content=content,
        media_type=_guess_media_type(item.name, item.mimeType),
        filename=item.name,
    )


async def _read_artifact_ref_inline(item: FileItem) -> FileAccessInline | None:
    ref = (item.artifactRef or "").strip()
    if not ref:
        return None
    content: bytes | None = None
    if ref.startswith("local:"):
        try:
            content = await fetch_bytes_from_local_path(ref[len("local:") :])
        except Exception:
            return None
    elif ref.startswith("url:"):
        try:
            content = await fetch_bytes_from_url(ref[len("url:") :])
        except Exception:
            return None
    elif ref.startswith("object:"):
        content = get_blob_store().load_object(ref[len("object:") :])
    if content is None:
        return None
    return FileAccessInline(
        content=content,
        media_type=_guess_media_type(item.name, item.mimeType),
        filename=item.name,
    )


def _oss_redirect(event_id: str, item: FileItem) -> FileAccessRedirect | None:
    settings = get_settings()
    if not settings.oss_enabled or not item.objectKey:
        return None
    if item.ossSyncState in ("pending", "failed"):
        return None
    service = _file_service_module.get_file_service()
    service.ensure_download_url(event_id, item)
    url = item.signedDownloadUrl or build_public_object_url(item.objectKey)
    if not url:
        return None
    return FileAccessRedirect(url=url, expires_at=None)


async def resolve_file_access(
    event_id: str,
    *,
    file_id: str | None = None,
    artifact_ref: str | None = None,
    path: str | None = None,
    record: EventRecord | None = None,
) -> FileAccessResult:
    event_record = record or await require_visible_async(event_id)
    item: FileItem | None = None
    workspace_path: str | None = None
    screenshot = False
    filename = "file"
    mime_type: str | None = None

    if file_id:
        item = next((f for f in event_record.files if f.id == file_id), None)
        if item is None:
            raise NotFoundError("文件不存在")
        workspace_path = workspace_path_from_artifact_ref(item.artifactRef or "")
        filename = item.name
        mime_type = item.mimeType
        if item.description == "browser_screenshot":
            screenshot = True

    if artifact_ref:
        if not event_references_artifact_ref(event_record, artifact_ref):
            raise NotFoundError("文件不存在")
        workspace_path = workspace_path_from_artifact_ref(artifact_ref)
        if item is None and workspace_path:
            item = next(
                (f for f in event_record.files if f.artifactRef == artifact_ref),
                None,
            )
            if item is not None:
                filename = item.name
                mime_type = item.mimeType
                if item.description == "browser_screenshot":
                    screenshot = True

    if path:
        screenshot = True
        from linli_workbench.services.stream_part_refs import event_references_workspace_path

        candidates = _workspace_paths_to_try(path, screenshot=True)
        if not candidates or not any(
            event_references_workspace_path(event_record, candidate) for candidate in candidates
        ):
            raise NotFoundError("浏览器截图不存在")
        workspace_path = candidates[0]
        filename = PurePosixPath(workspace_path).name

    if item is None and workspace_path:
        paths = _workspace_paths_to_try(workspace_path, screenshot=screenshot)
        inline = await _read_workspace_inline(paths, filename, mime_type)
        if inline is not None:
            return inline

    if item is not None:
        redirect = _oss_redirect(event_id, item)
        if redirect is not None:
            return redirect
        inline = _read_local_staging_inline(event_id, item)
        if inline is not None:
            return inline
        inline = _read_object_key_inline(event_id, item)
        if inline is not None:
            return inline
        inline = await _read_artifact_ref_inline(item)
        if inline is not None:
            return inline
        if workspace_path:
            paths = _workspace_paths_to_try(workspace_path, screenshot=screenshot)
            inline = await _read_workspace_inline(paths, filename, mime_type)
            if inline is not None:
                return inline

    raise NotFoundError("文件内容不存在")


def get_file_access_service() -> FileAccessService:
    return FileAccessService()


class FileAccessService:
    async def resolve(
        self,
        event_id: str,
        *,
        file_id: str | None = None,
        artifact_ref: str | None = None,
        path: str | None = None,
        record: EventRecord | None = None,
    ) -> FileAccessResult:
        return await resolve_file_access(
            event_id,
            file_id=file_id,
            artifact_ref=artifact_ref,
            path=path,
            record=record,
        )
