from __future__ import annotations

from linli_workbench.core.exceptions import AppError
from linli_workbench.integrations.copaw_files import workspace_path_from_artifact_ref
from linli_workbench.persistence.file_blob_store import build_public_object_url
from linli_workbench.schemas.workbench import FileItem, ScreenshotAccessEntry
from linli_workbench.services.browser_screenshot_service import (
    browser_screenshot_path_candidates,
    normalize_browser_screenshot_path,
)
from linli_workbench.services.file_access_urls import agent_file_access_url_by_id, file_access_url_for_item

BROWSER_SCREENSHOT_DESCRIPTION = "browser_screenshot"


def is_browser_screenshot_file(item: FileItem) -> bool:
    return item.description == BROWSER_SCREENSHOT_DESCRIPTION


def is_screenshot_access_file(item: FileItem) -> bool:
    """Browser-use preview paths stay resolvable after send_file delivery."""
    if is_browser_screenshot_file(item):
        return True
    local_path = workspace_path_from_artifact_ref(item.artifactRef or "")
    if not local_path:
        return False
    try:
        normalize_browser_screenshot_path(local_path)
    except AppError:
        return False
    return True


def is_human_visible_file(item: FileItem) -> bool:
    return not is_browser_screenshot_file(item)


def human_visible_files(items: list[FileItem]) -> list[FileItem]:
    return [item for item in items if is_human_visible_file(item)]


def _public_access_url(item: FileItem) -> str | None:
    if item.ossSyncState in ("pending", "failed"):
        return None
    object_key = (item.objectKey or "").strip()
    if not object_key:
        return None
    return build_public_object_url(object_key)


def file_item_for_api(event_id: str, item: FileItem) -> FileItem:
    data = item.model_dump()
    public_url = _public_access_url(item)
    if public_url:
        data["accessUrl"] = public_url
        data["signedDownloadUrl"] = public_url
    else:
        data["accessUrl"] = file_access_url_for_item(event_id, item.id)
    data["hiddenFromFileList"] = is_browser_screenshot_file(item)
    return FileItem(**data)


def file_items_for_api(event_id: str, items: list[FileItem]) -> list[FileItem]:
    return [
        file_item_for_api(event_id, item)
        for item in human_visible_files(items)
    ]


def screenshot_access_entries_for_api(
    event_id: str,
    items: list[FileItem],
) -> list[ScreenshotAccessEntry]:
    entries: list[ScreenshotAccessEntry] = []
    seen_paths: set[str] = set()
    access_url_by_file_id: dict[str, str] = {}

    for item in items:
        if not is_screenshot_access_file(item):
            continue
        local_path = workspace_path_from_artifact_ref(item.artifactRef or "")
        if not local_path:
            continue
        try:
            normalized, _ = normalize_browser_screenshot_path(local_path)
            candidates = browser_screenshot_path_candidates(normalized)
        except AppError:
            candidates = [local_path]

        access_url = access_url_by_file_id.get(item.id)
        if access_url is None:
            public_url = _public_access_url(item)
            access_url = public_url or file_access_url_for_item(event_id, item.id)
            access_url_by_file_id[item.id] = access_url

        for path in candidates:
            if path in seen_paths:
                continue
            seen_paths.add(path)
            public_url = _public_access_url(item)
            entries.append(
                ScreenshotAccessEntry(
                    path=path,
                    fileId=item.id,
                    accessUrl=access_url,
                    ossSyncState=item.ossSyncState,
                    signedDownloadUrl=public_url or item.signedDownloadUrl,
                )
            )
    return entries


def file_item_for_agent(item: FileItem) -> dict:
    data = item.model_dump(by_alias=True)
    data["fileId"] = data.pop("id")
    if is_browser_screenshot_file(item):
        return {}
    if item.source != "upload":
        data.pop("objectKey", None)
    else:
        data.pop("objectKey", None)
    local_path = None
    artifact_ref = item.artifactRef or ""
    if artifact_ref.startswith("local:"):
        local_path = artifact_ref[len("local:") :]
    if local_path:
        data["workspaceLocalPath"] = local_path
    return data


def file_views_for_agent_context(files: list[FileItem]) -> list[dict]:
    views: list[dict] = []
    for item in files:
        if is_browser_screenshot_file(item):
            continue
        view = file_item_for_agent(item)
        if view:
            views.append(view)
    return views


def agent_public_download_url(view: dict) -> str | None:
    """Return public OSS URL for agent HTTP GET when object is ready."""
    signed = view.get("signedDownloadUrl")
    if signed and str(signed).strip():
        return str(signed).strip()
    object_key = view.get("objectKey")
    if object_key and str(object_key).strip():
        return build_public_object_url(str(object_key).strip())
    return None


def agent_file_download_url(event_id: str, view: dict) -> str | None:
    """Best URL for Agent to HTTP GET a file (public OSS when ready, proxy when pending)."""
    oss_state = view.get("ossSyncState")
    if oss_state not in ("pending", "failed"):
        public = agent_public_download_url(view)
        if public:
            return public
    file_id = view.get("fileId") or view.get("id")
    if file_id:
        return agent_file_access_url_by_id(event_id, str(file_id))
    access_url = view.get("accessUrl")
    if access_url and str(access_url).strip():
        return str(access_url).strip()
    return None


def refresh_download_urls_for_prompt(event_id: str, items: list[FileItem]) -> None:
    from linli_workbench.services.file_service import get_file_service

    service = get_file_service()
    for item in items:
        if item.source == "upload":
            service.ensure_download_url(event_id, item)


# Backward-compatible alias (deprecated)
refresh_upload_signed_urls_for_prompt = refresh_download_urls_for_prompt


def prepare_files_for_agent_prompt(event_id: str, items: list[FileItem]) -> list[dict]:
    refresh_download_urls_for_prompt(event_id, items)
    return enrich_file_views_for_agent_prompt(
        event_id,
        file_views_for_agent_context(items),
    )


def enrich_file_views_for_agent_prompt(event_id: str, files: list[dict]) -> list[dict]:
    enriched: list[dict] = []
    for view in files:
        row = dict(view)
        url = agent_file_download_url(event_id, row)
        if url:
            row["downloadUrl"] = url
        enriched.append(row)
    return enriched
