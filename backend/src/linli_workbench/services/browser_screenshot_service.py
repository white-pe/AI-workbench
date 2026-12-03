from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath

from linli_workbench.core.config import get_settings
from linli_workbench.core.exceptions import AppError, NotFoundError
from linli_workbench.integrations.copaw_files import fetch_bytes_from_local_path
from linli_workbench.schemas.workbench import MessageAgent
from linli_workbench.services.event_access import require_visible_async
from linli_workbench.services.file_access_urls import file_access_url_by_path
from linli_workbench.services.stream_part_refs import stream_part_references_path


SCREENSHOT_MEDIA_TYPES = {
    ".gif": "image/gif",
    ".jpeg": "image/jpeg",
    ".jpg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


@dataclass(frozen=True)
class BrowserScreenshot:
    content: bytes
    media_type: str
    name: str
    source_url: str


@dataclass(frozen=True)
class BrowserScreenshotUrl:
    path: str
    url: str


def normalize_browser_screenshot_path(local_path: str) -> tuple[str, str]:
    path = PurePosixPath(local_path.strip())
    workspace_root = PurePosixPath(get_settings().copaw_workspace_root.as_posix())

    if not local_path.strip() or not path.is_absolute() or ".." in path.parts:
        raise AppError("浏览器截图路径无效", status_code=422)
    try:
        path.relative_to(workspace_root)
    except ValueError as exc:
        raise AppError("浏览器截图路径不属于 CoPaw 工作区", status_code=403) from exc

    media_type = SCREENSHOT_MEDIA_TYPES.get(path.suffix.lower())
    if media_type is None:
        raise AppError("浏览器截图文件类型不受支持", status_code=415)
    return str(path), media_type


def browser_screenshot_path_candidates(local_path: str) -> list[str]:
    normalized_path, _media_type = normalize_browser_screenshot_path(local_path)
    parts = list(PurePosixPath(normalized_path).parts)
    candidates = [normalized_path]
    pairs = set(zip(parts, parts[1:]))
    if ("browser", "screenshots") not in pairs:
        return candidates

    for index in range(len(parts) - 2):
        if parts[index : index + 3] == ["browser", "browser", "screenshots"]:
            collapsed = str(PurePosixPath(*parts[: index + 1], *parts[index + 2 :]))
            candidates.append(collapsed)

    for index in range(len(parts) - 1):
        if parts[index : index + 2] == ["browser", "screenshots"]:
            if index > 0 and parts[index - 1] == "browser":
                continue
            expanded = str(PurePosixPath(*parts[: index + 1], "browser", *parts[index + 1 :]))
            candidates.append(expanded)

    return list(dict.fromkeys(candidates))


class BrowserScreenshotService:
    async def _resolve_referenced_paths(self, event_id: str, local_path: str) -> tuple[list[str], str]:
        normalized_path, media_type = normalize_browser_screenshot_path(local_path)
        candidate_paths = browser_screenshot_path_candidates(normalized_path)
        record = await require_visible_async(event_id)
        if not any(
            stream_part_references_path(part, candidate_path)
            for message in record.messages
            if isinstance(message, MessageAgent)
            for part in message.streamParts
            for candidate_path in candidate_paths
        ):
            raise NotFoundError("浏览器截图不存在")
        return candidate_paths, media_type

    async def _fetch_with_path_fallback(self, paths: list[str]) -> tuple[bytes, str]:
        last_exc: Exception | None = None
        for path in paths:
            try:
                return await fetch_bytes_from_local_path(path), path
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
        if last_exc is not None:
            raise last_exc
        raise NotFoundError("浏览器截图不存在")

    async def get(self, event_id: str, local_path: str) -> BrowserScreenshot:
        from linli_workbench.services.file_access_service import resolve_file_access

        candidate_paths, media_type = await self._resolve_referenced_paths(event_id, local_path)
        try:
            result = await resolve_file_access(event_id, path=candidate_paths[0])
            if result.kind == "inline":
                resolved_path = candidate_paths[0]
                return BrowserScreenshot(
                    content=result.content,
                    media_type=result.media_type,
                    name=PurePosixPath(resolved_path).name,
                    source_url=file_access_url_by_path(event_id, resolved_path),
                )
        except NotFoundError:
            pass
        content, resolved_path = await self._fetch_with_path_fallback(candidate_paths)
        return BrowserScreenshot(
            content=content,
            media_type=media_type,
            name=PurePosixPath(resolved_path).name,
            source_url=file_access_url_by_path(event_id, resolved_path),
        )

    async def url(self, event_id: str, local_path: str) -> BrowserScreenshotUrl:
        candidate_paths, _media_type = await self._resolve_referenced_paths(event_id, local_path)
        normalized_path = candidate_paths[0]
        return BrowserScreenshotUrl(
            path=normalized_path,
            url=file_access_url_by_path(event_id, normalized_path),
        )


def get_browser_screenshot_service() -> BrowserScreenshotService:
    return BrowserScreenshotService()
