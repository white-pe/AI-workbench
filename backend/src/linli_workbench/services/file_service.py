from __future__ import annotations
import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import logging
from pathlib import Path
import re
from typing import Any
from urllib.parse import unquote, urlparse
from uuid import uuid4

from linli_workbench.core.config import get_settings
from linli_workbench.core.exceptions import NotFoundError, UnsupportedMediaError
from linli_workbench.domain.workflow_spec import AuditLogRecord
from linli_workbench.integrations.copaw_files import (
    fetch_bytes_from_local_path,
    fetch_bytes_from_url,
)
from linli_workbench.persistence.db.sync_bridge import run_async
from linli_workbench.persistence.file_blob_store import (
    build_public_object_url,
    build_user_upload_object_key,
    get_blob_store,
)
from linli_workbench.persistence.memory_store import get_store, now_datetime
from linli_workbench.persistence.records import EventRecord
from linli_workbench.realtime.connection_manager import get_ws_manager
from linli_workbench.schemas.workbench import FileItem, MessageAgent, StreamPart
from linli_workbench.observability.metrics import alerts, metrics

_EXT_MAP = {
    ".doc": "doc",
    ".docx": "doc",
    ".pdf": "pdf",
    ".ppt": "ppt",
    ".pptx": "ppt",
    ".xls": "xls",
    ".xlsx": "xls",
    ".txt": "txt",
    ".md": "txt",
    ".csv": "txt",
    ".json": "txt",
    ".log": "txt",
}

_IMAGE_MIME_BY_SUFFIX = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
}

_TEXT_MIME_TYPES = {
    "application/json",
    "application/xml",
    "application/yaml",
    "text/csv",
    "text/markdown",
}

logger = logging.getLogger(__name__)


def _guess_ext(filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    return _EXT_MAP.get(suffix, "doc")


def _mime_from_filename(filename: str) -> str | None:
    suffix = Path(filename).suffix.lower()
    return _IMAGE_MIME_BY_SUFFIX.get(suffix)


def _format_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes // 1024} KB"
    return f"{num_bytes / (1024 * 1024):.1f} MB"


def artifact_ref_from_dict(artifact: dict) -> str | None:
    url = artifact.get("url")
    if isinstance(url, str) and url.strip().lower().startswith(("http://", "https://")):
        return f"url:{url.strip()}"
    local_path = artifact.get("localPath")
    if isinstance(local_path, str) and local_path.strip():
        return f"local:{Path(local_path.strip()).as_posix()}"
    object_key = artifact.get("objectKey")
    if isinstance(object_key, str) and object_key.strip():
        return f"object:{object_key.strip()}"
    return None


def _normalize_path_string(value: str) -> str:
    return Path(value.strip()).as_posix()


def _local_path_from_file_url(url: str) -> str | None:
    parsed = urlparse(url.strip())
    if parsed.scheme != "file":
        return None
    path = unquote(parsed.path)
    if not path:
        return None
    return _normalize_path_string(path)


def _iter_send_file_payload_candidates(payload: Any) -> list[Any]:
    if payload is None:
        return []
    if isinstance(payload, str):
        stripped = payload.strip()
        if not stripped:
            return []
        try:
            return _iter_send_file_payload_candidates(json.loads(stripped))
        except json.JSONDecodeError:
            return []
    if isinstance(payload, list):
        candidates: list[Any] = []
        for item in payload:
            candidates.extend(_iter_send_file_payload_candidates(item))
        return candidates
    if isinstance(payload, dict):
        candidates = [payload]
        content = payload.get("content")
        if isinstance(content, list):
            for item in content:
                candidates.extend(_iter_send_file_payload_candidates(item))
        return candidates
    return []


def _artifact_dict_from_send_file_block(obj: Any) -> dict | None:
    if not isinstance(obj, dict):
        return None

    if obj.get("type") in ("file", "image"):
        source = obj.get("source")
        filename = obj.get("filename") or obj.get("file_name") or obj.get("name")
        name = (
            filename.strip() if isinstance(filename, str) and filename.strip() else None
        )
        local_path: str | None = None
        url: str | None = None
        if isinstance(source, dict):
            src_url = source.get("url")
            if isinstance(src_url, str) and src_url.strip():
                src = src_url.strip()
                if src.lower().startswith(("http://", "https://")):
                    url = src
                else:
                    local_path = _local_path_from_file_url(src) or (
                        _normalize_path_string(src) if src.startswith("/") else None
                    )
        if not local_path and not url:
            return None
        artifact: dict[str, Any] = {}
        if name:
            artifact["name"] = name
        elif local_path:
            artifact["name"] = Path(local_path).name
        if local_path:
            artifact["localPath"] = local_path
        if url:
            artifact["url"] = url
        mime = obj.get("mimeType") or obj.get("mime_type")
        if isinstance(mime, str) and mime.strip():
            artifact["mimeType"] = mime.strip()
        elif artifact.get("name"):
            inferred = _mime_from_filename(str(artifact["name"]))
            if inferred:
                artifact["mimeType"] = inferred
        return artifact if artifact_ref_from_dict(artifact) else None

    name = obj.get("name") or obj.get("fileName") or obj.get("filename")
    local_path = (
        obj.get("localPath")
        or obj.get("local_path")
        or obj.get("file_path")
        or obj.get("filePath")
    )
    url = obj.get("url")
    object_key = obj.get("objectKey") or obj.get("object_key")

    if isinstance(local_path, str) and local_path.strip():
        local_path = _normalize_path_string(local_path)
    else:
        local_path = None

    if isinstance(url, str) and url.strip():
        url_stripped = url.strip()
        if url_stripped.lower().startswith("file://"):
            parsed_local = _local_path_from_file_url(url_stripped)
            if parsed_local:
                local_path = parsed_local
            url = None
        elif not url_stripped.lower().startswith(("http://", "https://")):
            url = None
    else:
        url = None

    if not any(
        isinstance(v, str) and v.strip() for v in (name, local_path, url, object_key)
    ):
        return None

    artifact = {}
    if isinstance(name, str) and name.strip():
        artifact["name"] = name.strip()
    elif local_path:
        artifact["name"] = Path(local_path).name
    if local_path:
        artifact["localPath"] = local_path
    if isinstance(url, str) and url.strip():
        artifact["url"] = url.strip()
    if isinstance(object_key, str) and object_key.strip():
        artifact["objectKey"] = object_key.strip()
    mime = obj.get("mimeType") or obj.get("mime_type")
    if isinstance(mime, str):
        artifact["mimeType"] = mime
    return artifact


def _artifact_dict_from_tool_payload(payload: Any) -> dict | None:
    for candidate in _iter_send_file_payload_candidates(payload):
        artifact = _artifact_dict_from_send_file_block(candidate)
        if artifact is not None:
            return artifact
    return None


def collect_send_file_artifacts_from_part(part: StreamPart) -> list[dict]:
    artifacts: list[dict] = []
    seen_refs: set[str] = set()
    for payload in (part.toolInput, part.toolOutput):
        for candidate in _iter_send_file_payload_candidates(payload):
            artifact = _artifact_dict_from_send_file_block(candidate)
            if artifact is None:
                continue
            ref = artifact_ref_from_dict(artifact)
            if ref is None or ref in seen_refs:
                continue
            seen_refs.add(ref)
            artifacts.append(artifact)
    return artifacts


def _collect_send_file_artifacts(
    stream_parts: list[StreamPart],
    *,
    tool_name: str,
) -> list[dict]:
    artifacts: list[dict] = []
    seen_refs: set[str] = set()
    for part in stream_parts:
        if part.toolName != tool_name:
            continue
        for artifact in collect_send_file_artifacts_from_part(part):
            ref = artifact_ref_from_dict(artifact)
            if ref is None or ref in seen_refs:
                continue
            seen_refs.add(ref)
            artifacts.append(artifact)
    return artifacts


def find_registered_artifact(record: EventRecord, ref: str) -> FileItem | None:
    for item in record.files:
        if item.artifactRef == ref:
            return item
    if ref.startswith("object:"):
        object_key = ref[len("object:") :]
        for item in record.files:
            if item.source == "artifact" and item.objectKey == object_key:
                return item
    return None


@dataclass(frozen=True)
class FileDownload:
    item: FileItem
    content: bytes
    media_type: str


@dataclass(frozen=True)
class TextPreview:
    item: FileItem
    content: str
    media_type: str


class FileService:
    def __init__(self) -> None:
        self.store = get_store()
        self.blobs = get_blob_store()
        self._send_file_ingest_locks: dict[str, asyncio.Lock] = {}
        self._send_file_event_ingest_locks: dict[str, asyncio.Lock] = {}
        self._send_file_ingest_tasks: dict[str, set[asyncio.Task[Any]]] = {}

    def _schedule_send_file_ingest_task(
        self,
        event_id: str,
        coro: Any,
    ) -> None:
        task = asyncio.create_task(coro)
        tasks = self._send_file_ingest_tasks.setdefault(event_id, set())
        tasks.add(task)

        def _done(done_task: asyncio.Task[Any]) -> None:
            tasks.discard(done_task)
            if not tasks:
                self._send_file_ingest_tasks.pop(event_id, None)
            if done_task.cancelled():
                return
            exc = done_task.exception()
            if exc is not None:
                logger.exception(
                    "send_file stream ingest failed for event %s",
                    event_id,
                    exc_info=exc,
                )

        task.add_done_callback(_done)

    async def drain_send_file_ingest_tasks(self, event_id: str) -> None:
        pending = list(self._send_file_ingest_tasks.pop(event_id, set()))
        if not pending:
            return
        results = await asyncio.gather(*pending, return_exceptions=True)
        for result in results:
            if isinstance(result, Exception):
                logger.exception(
                    "send_file stream ingest failed for event %s",
                    event_id,
                    exc_info=result,
                )

    def _visible_record(self, event_id: str) -> EventRecord:
        from linli_workbench.services.event_access import require_visible_async

        return run_async(require_visible_async(event_id, store=self.store))

    async def _visible_record_async(self, event_id: str) -> EventRecord:
        from linli_workbench.services.event_access import require_visible_async

        return await require_visible_async(event_id, store=self.store)

    def list_files(self, event_id: str) -> list[FileItem]:
        from linli_workbench.services.file_views import file_items_for_api

        record = self._visible_record(event_id)
        return file_items_for_api(event_id, record.files)

    def list_staged_files(self, event_id: str) -> list[FileItem]:
        return run_async(self.list_staged_files_async(event_id))

    async def list_staged_files_async(self, event_id: str) -> list[FileItem]:
        from linli_workbench.services.file_views import file_items_for_api

        await self._visible_record_async(event_id)
        staged = await self.store._repo().load_staged_files_async(event_id)
        return file_items_for_api(event_id, staged)

    def get_item(self, event_id: str, file_id: str) -> FileItem:
        record = self._visible_record(event_id)
        item = next((f for f in record.files if f.id == file_id), None)
        if item is None:
            raise NotFoundError("文件不存在")
        return item

    async def upload(
        self,
        event_id: str,
        filename: str,
        content: bytes,
        mime_type: str | None = None,
    ) -> FileItem:
        self._visible_record(event_id)
        return await self.create_file(
            event_id,
            filename,
            content,
            get_settings().demo_user_name,
            mime_type,
        )

    async def upload_staged(
        self,
        event_id: str,
        filename: str,
        content: bytes,
        mime_type: str | None = None,
    ) -> FileItem:
        record = self._visible_record(event_id)
        item = await self._create_file_entry(
            event_id,
            filename,
            content,
            get_settings().demo_user_name,
            mime_type,
        )
        record.staged_files.append(item)
        await self.store.persist_staged_file_async(event_id, item)
        return item

    async def commit_staged(self, event_id: str, file_ids: list[str]) -> list[FileItem]:
        record = self._visible_record(event_id)
        if not file_ids:
            return []

        committed: list[FileItem] = []
        remaining: list[FileItem] = []
        id_set = set(file_ids)
        for item in record.staged_files:
            if item.id in id_set:
                committed.append(item)
            else:
                remaining.append(item)

        if len(committed) != len(id_set):
            found_ids = {item.id for item in committed}
            missing = [file_id for file_id in file_ids if file_id not in found_ids]
            raise NotFoundError(f"暂存文件不存在：{', '.join(missing)}")

        record.staged_files = remaining
        record.files.extend(committed)
        for item in committed:
            self.ensure_download_url(event_id, item)
        await self.store.persist_files_async(event_id, record)
        for item in committed:
            await self.store.delete_staged_file_async(event_id, item.id)
        await self.broadcast_files_updated(event_id)
        return committed

    async def delete_staged(self, event_id: str, file_id: str) -> None:
        record = self._visible_record(event_id)
        item = next((f for f in record.staged_files if f.id == file_id), None)
        if item is None:
            raise NotFoundError("暂存文件不存在")
        record.staged_files = [f for f in record.staged_files if f.id != file_id]
        self._delete_blob(event_id, file_id, item=item)
        await self.store.delete_staged_file_async(event_id, file_id)

    async def create_text_artifact(
        self,
        event_id: str,
        filename: str,
        content: str,
        author: str,
    ) -> FileItem:
        safe_filename = self._sanitize_filename(filename)
        if not safe_filename.endswith(".txt"):
            safe_filename = f"{safe_filename}.txt"
        record = self._visible_record(event_id)
        item = await self._create_file_entry(
            event_id,
            safe_filename,
            content.encode("utf-8"),
            author,
            "text/plain; charset=utf-8",
            source="generated",
        )
        record.files.append(item)
        await self.store.persist_files_async(event_id, record)
        return item

    @staticmethod
    def _send_file_ingest_lock_key(event_id: str, artifact_ref: str) -> str:
        return f"{event_id}:{artifact_ref}"

    def _send_file_ingest_lock(self, lock_key: str) -> asyncio.Lock:
        lock = self._send_file_ingest_locks.get(lock_key)
        if lock is None:
            lock = asyncio.Lock()
            self._send_file_ingest_locks[lock_key] = lock
        return lock

    def _send_file_event_ingest_lock(self, event_id: str) -> asyncio.Lock:
        lock = self._send_file_event_ingest_locks.get(event_id)
        if lock is None:
            lock = asyncio.Lock()
            self._send_file_event_ingest_locks[event_id] = lock
        return lock

    @staticmethod
    def _send_file_ingest_payload_base(
        event_id: str,
        message_id: str,
        *,
        artifact_ref: str,
        name: str,
        mime_type: str | None,
        tool_call_id: str | None,
        part_id: str,
        access_url: str | None = None,
    ) -> dict[str, Any]:
        from linli_workbench.services.file_access_urls import (
            file_access_url_by_artifact_ref,
        )

        payload: dict[str, Any] = {
            "eventId": event_id,
            "messageId": message_id,
            "artifactRef": artifact_ref,
            "name": name,
            "partId": part_id,
            "accessUrl": access_url
            or file_access_url_by_artifact_ref(event_id, artifact_ref),
        }
        if mime_type:
            payload["mimeType"] = mime_type
        if tool_call_id:
            payload["toolCallId"] = tool_call_id
        return payload

    async def _broadcast_send_file_ingesting(
        self,
        event_id: str,
        message_id: str,
        *,
        artifact_ref: str,
        name: str,
        mime_type: str | None,
        tool_call_id: str | None,
        part_id: str,
    ) -> None:
        await get_ws_manager().broadcast(
            event_id,
            "file.ingesting",
            self._send_file_ingest_payload_base(
                event_id,
                message_id,
                artifact_ref=artifact_ref,
                name=name,
                mime_type=mime_type,
                tool_call_id=tool_call_id,
                part_id=part_id,
            ),
        )

    async def _broadcast_screenshot_access_updated(
        self,
        event_id: str,
        item: FileItem,
    ) -> None:
        from linli_workbench.services.file_views import screenshot_access_entries_for_api

        entries = screenshot_access_entries_for_api(event_id, [item])
        if not entries:
            return
        await get_ws_manager().broadcast(
            event_id,
            "screenshot.access.updated",
            {"entries": [entry.model_dump(by_alias=True) for entry in entries]},
        )

    async def _broadcast_send_file_ingested(
        self,
        event_id: str,
        message_id: str,
        item: FileItem,
        *,
        artifact_ref: str,
        tool_call_id: str | None,
        part_id: str,
    ) -> None:
        from linli_workbench.services.file_views import file_item_for_api

        payload = self._send_file_ingest_payload_base(
            event_id,
            message_id,
            artifact_ref=artifact_ref,
            name=item.name,
            mime_type=item.mimeType,
            tool_call_id=tool_call_id,
            part_id=part_id,
        )
        payload["file"] = file_item_for_api(event_id, item).model_dump(by_alias=True)
        await get_ws_manager().broadcast(event_id, "file.ingested", payload)

    async def _broadcast_send_file_ingest_failed(
        self,
        event_id: str,
        message_id: str,
        *,
        artifact_ref: str,
        name: str,
        mime_type: str | None,
        tool_call_id: str | None,
        part_id: str,
        error_code: str = "fetch_failed",
    ) -> None:
        payload = self._send_file_ingest_payload_base(
            event_id,
            message_id,
            artifact_ref=artifact_ref,
            name=name,
            mime_type=mime_type,
            tool_call_id=tool_call_id,
            part_id=part_id,
        )
        payload["errorCode"] = error_code
        await get_ws_manager().broadcast(event_id, "file.ingest_failed", payload)

    async def ingest_send_file_part_if_ready(
        self,
        event_id: str,
        message_id: str,
        part: StreamPart,
        *,
        node_id: str | None,
        actor_name: str,
    ) -> list[FileItem]:
        settings = get_settings()
        if part.toolName != settings.send_file_tool_name:
            return []
        if part.type != "tool_result" or part.status != "done":
            return []

        artifacts = collect_send_file_artifacts_from_part(part)
        if not artifacts:
            return []

        ingested: list[FileItem] = []
        for artifact in artifacts:
            item = await self._ingest_send_file_artifact_streaming(
                event_id,
                message_id,
                artifact,
                part=part,
                node_id=node_id,
                actor_name=actor_name,
            )
            if item is not None:
                ingested.append(item)
        return ingested

    async def ingest_screenshot_part_if_ready(
        self,
        event_id: str,
        message_id: str,
        part: StreamPart,
        *,
        node_id: str | None,
        actor_name: str,
    ) -> list[FileItem]:
        from linli_workbench.services.browser_screenshot_paths import (
            collect_screenshot_paths_from_part,
        )
        from linli_workbench.services.browser_screenshot_service import (
            normalize_browser_screenshot_path,
        )
        from linli_workbench.services.file_views import BROWSER_SCREENSHOT_DESCRIPTION

        settings = get_settings()
        if part.toolName != settings.browser_use_tool_name:
            return []
        if part.type != "tool_result" or part.status != "done":
            return []
        from linli_workbench.services.browser_screenshot_paths import (
            is_browser_screenshot_action,
        )

        sibling_parts: list[StreamPart] = []
        record = await self.store.require_async(event_id)
        message = next(
            (
                m
                for m in record.messages
                if isinstance(m, MessageAgent) and m.id == message_id
            ),
            None,
        )
        if message is not None:
            sibling_parts = list(message.streamParts)
        screenshot_action = is_browser_screenshot_action(part) or any(
            candidate.type == "tool_call"
            and candidate.toolCallId
            and candidate.toolCallId == part.toolCallId
            and is_browser_screenshot_action(candidate)
            for candidate in sibling_parts
        )
        if not screenshot_action:
            return []

        paths = collect_screenshot_paths_from_part(part, sibling_parts=sibling_parts)
        if not paths:
            return []

        ingested: list[FileItem] = []
        for raw_path in paths:
            try:
                normalized_path, media_type = normalize_browser_screenshot_path(
                    raw_path
                )
            except Exception:
                continue
            artifact = {
                "name": Path(normalized_path).name,
                "localPath": normalized_path,
                "mimeType": media_type,
            }
            item = await self._ingest_send_file_artifact_streaming(
                event_id,
                message_id,
                artifact,
                part=part,
                node_id=node_id,
                actor_name=actor_name,
                description=BROWSER_SCREENSHOT_DESCRIPTION,
            )
            if item is not None:
                ingested.append(item)
        return ingested

    async def _promote_browser_screenshot_deliverable(
        self,
        event_id: str,
        record: EventRecord,
        item: FileItem,
    ) -> FileItem:
        """send_file_to_user delivery makes a browser screenshot human-visible."""
        from linli_workbench.services.file_views import BROWSER_SCREENSHOT_DESCRIPTION

        if item.description != BROWSER_SCREENSHOT_DESCRIPTION:
            return item
        item.description = None
        await self.store.persist_file_item_async(event_id, item, record=record)
        return item

    async def _ingest_send_file_artifact_streaming(
        self,
        event_id: str,
        message_id: str,
        artifact: dict,
        *,
        part: StreamPart,
        node_id: str | None,
        actor_name: str,
        description: str | None = None,
    ) -> FileItem | None:
        ref = artifact_ref_from_dict(artifact)
        if ref is None:
            return None

        lock_key = self._send_file_ingest_lock_key(event_id, ref)
        async with self._send_file_event_ingest_lock(event_id):
            async with self._send_file_ingest_lock(lock_key):
                record = await self.store.require_async(event_id)
                existing = find_registered_artifact(record, ref)
                name = str(artifact.get("name") or "交付物")
                mime_type = (
                    artifact.get("mimeType")
                    if isinstance(artifact.get("mimeType"), str)
                    else None
                )
                if existing is not None:
                    if description is None:
                        existing = await self._promote_browser_screenshot_deliverable(
                            event_id, record, existing
                        )
                    await self._broadcast_send_file_ingested(
                        event_id,
                        message_id,
                        existing,
                        artifact_ref=ref,
                        tool_call_id=part.toolCallId,
                        part_id=part.id,
                    )
                    return existing

                await self._broadcast_send_file_ingesting(
                    event_id,
                    message_id,
                    artifact_ref=ref,
                    name=name,
                    mime_type=mime_type,
                    tool_call_id=part.toolCallId,
                    part_id=part.id,
                )

                ingested = await self.ingest_artifacts_from_agent(
                    event_id,
                    [artifact],
                    actor_name,
                    node_id=node_id,
                    record=record,
                    default_description=description,
                )
                if ingested:
                    item = ingested[0]
                    if description and not item.description:
                        item.description = description
                    await self._broadcast_send_file_ingested(
                        event_id,
                        message_id,
                        item,
                        artifact_ref=ref,
                        tool_call_id=part.toolCallId,
                        part_id=part.id,
                    )
                    return item

                object_key = artifact.get("objectKey")
                if isinstance(object_key, str) and object_key.strip():
                    registered = await self.register_artifacts(
                        event_id,
                        [artifact],
                        actor_name,
                        record=record,
                    )
                    if registered:
                        item = registered[0]
                        await self._broadcast_send_file_ingested(
                            event_id,
                            message_id,
                            item,
                            artifact_ref=ref,
                            tool_call_id=part.toolCallId,
                            part_id=part.id,
                        )
                        return item

                await self._broadcast_send_file_ingest_failed(
                    event_id,
                    message_id,
                    artifact_ref=ref,
                    name=name,
                    mime_type=mime_type,
                    tool_call_id=part.toolCallId,
                    part_id=part.id,
                )
                return None

    async def register_send_files_from_stream_parts(
        self,
        event_id: str,
        stream_parts: list[StreamPart],
        *,
        node_id: str,
        actor_name: str,
        record: EventRecord | None = None,
    ) -> list[FileItem]:
        await self.drain_send_file_ingest_tasks(event_id)
        tool_name = get_settings().send_file_tool_name
        artifacts = _collect_send_file_artifacts(stream_parts, tool_name=tool_name)
        if not artifacts:
            return []

        ingested: list[FileItem] = []
        async with self._send_file_event_ingest_lock(event_id):
            for artifact in artifacts:
                ref = artifact_ref_from_dict(artifact)
                if ref is None:
                    continue
                lock_key = self._send_file_ingest_lock_key(event_id, ref)
                async with self._send_file_ingest_lock(lock_key):
                    event_record = await self.store.require_async(event_id)
                    existing = find_registered_artifact(event_record, ref)
                    if existing is not None:
                        ingested.append(
                            await self._promote_browser_screenshot_deliverable(
                                event_id, event_record, existing
                            )
                        )
                        continue

                    batch = await self.ingest_artifacts_from_agent(
                        event_id,
                        [artifact],
                        actor_name,
                        node_id=node_id,
                        record=event_record,
                    )
                    if batch:
                        ingested.append(
                            await self._promote_browser_screenshot_deliverable(
                                event_id, event_record, batch[0]
                            )
                        )
                        continue

                    registered = await self.register_artifacts(
                        event_id,
                        [artifact],
                        actor_name,
                        record=event_record,
                    )
                    if registered:
                        ingested.append(registered[0])
        return ingested

    async def register_artifacts(
        self,
        event_id: str,
        artifacts: list[dict],
        author: str,
        *,
        record: EventRecord | None = None,
    ) -> list[FileItem]:
        event_record = record or await self._visible_record_async(event_id)
        registered: list[FileItem] = []
        seen_refs: set[str] = set()
        for artifact in artifacts:
            ref = artifact_ref_from_dict(artifact)
            if ref is None:
                continue
            if ref in seen_refs:
                existing = find_registered_artifact(event_record, ref)
                if existing is not None:
                    registered.append(existing)
                continue
            existing = find_registered_artifact(event_record, ref)
            if existing is not None:
                seen_refs.add(ref)
                registered.append(existing)
                continue

            object_key = artifact.get("objectKey")
            if not isinstance(object_key, str) or not object_key.strip():
                continue
            name = str(artifact.get("name") or Path(object_key).name or "交付物")
            mime_type = artifact.get("mimeType")
            if not isinstance(mime_type, str):
                mime_type = None
            byte_size = artifact.get("byteSize")
            item = FileItem(
                id=f"f-{event_id}-artifact-{uuid4().hex[:8]}",
                name=self._sanitize_filename(name),
                who=author,
                when=now_datetime(),
                size=_format_size(byte_size) if isinstance(byte_size, int) else "未知",
                ext=_guess_ext(name),  # type: ignore[arg-type]
                mimeType=mime_type,
                byteSize=byte_size if isinstance(byte_size, int) else None,
                objectKey=object_key.strip(),
                artifactRef=ref,
                source="artifact",
                description=artifact.get("description")
                if isinstance(artifact.get("description"), str)
                else None,
            )
            seen_refs.add(ref)
            event_record.files.append(item)
            registered.append(item)
            await self.store.persist_file_item_async(event_id, item, record=event_record)
        if registered:
            await self.broadcast_files_updated(event_id, record=event_record)
        return registered

    async def _audit_send_file_ingest_failed(
        self,
        event_id: str,
        *,
        node_id: str | None,
        artifact: dict,
        error: str,
    ) -> None:
        record = await self._visible_record_async(event_id)
        payload: dict[str, Any] = {
            "name": artifact.get("name"),
            "localPath": artifact.get("localPath"),
            "url": artifact.get("url"),
            "error": error[:500],
        }
        if node_id:
            payload["node_id"] = node_id
        await self.store.append_audit_entry_async(
            event_id,
            record,
            AuditLogRecord(
                action="workflow.send_file_ingest_failed",
                at=now_datetime(),
                payload=payload,
            ),
        )
        metrics.inc("file.ingest.failures.total", source="send_file", error=error[:64])
        alerts.emit(
            "file_ingest_failed",
            "Agent 交付文件 ingest 失败",
            eventId=event_id,
            nodeId=node_id,
            error=error[:500],
        )

    async def ingest_artifacts_from_agent(
        self,
        event_id: str,
        artifacts: list[dict],
        author: str,
        *,
        node_id: str | None = None,
        record: EventRecord | None = None,
        default_description: str | None = None,
    ) -> list[FileItem]:
        event_record = record or await self._visible_record_async(event_id)
        ingested: list[FileItem] = []
        seen_refs: set[str] = set()
        for artifact in artifacts:
            ref = artifact_ref_from_dict(artifact)
            if ref is not None:
                if ref in seen_refs:
                    existing = find_registered_artifact(event_record, ref)
                    if existing is not None:
                        ingested.append(existing)
                    continue
                existing = find_registered_artifact(event_record, ref)
                if existing is not None:
                    seen_refs.add(ref)
                    if default_description is None:
                        existing = await self._promote_browser_screenshot_deliverable(
                            event_id, event_record, existing
                        )
                    ingested.append(existing)
                    continue

            name = str(artifact.get("name") or "交付物")
            description = (
                artifact.get("description")
                if isinstance(artifact.get("description"), str)
                else default_description
            )
            mime_type = (
                artifact.get("mimeType")
                if isinstance(artifact.get("mimeType"), str)
                else None
            )
            local_path = artifact.get("localPath")
            url = artifact.get("url")

            content: bytes | None = None
            fetch_error: str | None = None
            try:
                if isinstance(url, str) and url.strip().lower().startswith(
                    ("http://", "https://")
                ):
                    content = await fetch_bytes_from_url(url.strip())
                elif isinstance(local_path, str) and local_path.strip():
                    content = await fetch_bytes_from_local_path(local_path.strip())
            except Exception as exc:
                fetch_error = str(exc)

            if content is None:
                if ref is not None or local_path or url:
                    await self._audit_send_file_ingest_failed(
                        event_id,
                        node_id=node_id,
                        artifact=artifact,
                        error=fetch_error or "fetch_failed",
                    )
                continue

            if ref is not None:
                seen_refs.add(ref)
            item = await self.ingest_artifact_bytes(
                event_id,
                name,
                content,
                author,
                description=description,
                mime_type=mime_type,
                artifact_ref=ref,
                record=event_record,
            )
            ingested.append(item)

        if ingested:
            await self.broadcast_files_updated(event_id, record=event_record)
        return ingested

    async def ingest_artifact_bytes(
        self,
        event_id: str,
        filename: str,
        content: bytes,
        author: str,
        *,
        description: str | None = None,
        mime_type: str | None = None,
        artifact_ref: str | None = None,
        record: EventRecord | None = None,
    ) -> FileItem:
        event_record = record or await self._visible_record_async(event_id)
        if artifact_ref is not None:
            existing = find_registered_artifact(event_record, artifact_ref)
            if existing is not None:
                return existing
        item = await self._create_file_entry(
            event_id,
            self._sanitize_filename(filename),
            content,
            author,
            mime_type,
            source="artifact",
        )
        if description:
            item.description = description
        if artifact_ref is not None:
            item.artifactRef = artifact_ref
        self.ensure_download_url(event_id, item)
        event_record.files.append(item)
        await self.store.persist_file_item_async(event_id, item, record=event_record)
        return item

    def user_upload_object_key(self, event_id: str, file_id: str, filename: str) -> str:
        settings = get_settings()
        return build_user_upload_object_key(
            event_id, file_id, filename, settings.oss_key_prefix
        )

    def _signed_url_still_valid(self, item: FileItem, *, force: bool) -> bool:
        del force
        if not item.signedDownloadUrl:
            return False
        object_key = (item.objectKey or "").strip()
        if not object_key:
            return False
        expected = build_public_object_url(object_key)
        return bool(expected and item.signedDownloadUrl.strip() == expected)

    @staticmethod
    def _oss_sync_allows_public_url(item: FileItem) -> bool:
        return item.ossSyncState not in ("pending", "failed")

    @staticmethod
    def _locate_file_item(record: EventRecord, file_id: str) -> tuple[FileItem | None, bool]:
        item = next((f for f in record.files if f.id == file_id), None)
        if item is not None:
            return item, False
        item = next((f for f in record.staged_files if f.id == file_id), None)
        if item is not None:
            return item, True
        return None, False

    def _reconcile_pending_oss_if_object_exists(self, item: FileItem) -> bool:
        settings = get_settings()
        if not settings.oss_enabled or item.ossSyncState != "pending":
            return False
        object_key = (item.objectKey or "").strip()
        if not object_key:
            return False
        try:
            content = self.blobs.load_object(object_key)
        except Exception:
            return False
        if content is None:
            return False
        item.ossSyncState = "ready"
        return True

    def ensure_download_url(
        self,
        event_id: str,
        item: FileItem,
        *,
        force: bool = False,
    ) -> FileItem:
        settings = get_settings()
        if not settings.oss_enabled or not item.objectKey:
            item.signedDownloadUrl = None
            item.signedUrlExpiresAt = None
            return item
        self._reconcile_pending_oss_if_object_exists(item)
        if not self._oss_sync_allows_public_url(item):
            item.signedDownloadUrl = None
            item.signedUrlExpiresAt = None
            return item
        if not force and self._signed_url_still_valid(item, force=False):
            return item

        object_key = item.objectKey or self.user_upload_object_key(
            event_id, item.id, item.name
        )
        url = build_public_object_url(object_key)
        if url:
            item.signedDownloadUrl = url
        else:
            item.signedDownloadUrl = None
        item.signedUrlExpiresAt = None
        return item

    async def ensure_download_urls_for_event_async(
        self,
        event_id: str,
        *,
        force: bool = False,
    ) -> list[FileItem]:
        record = await self._visible_record_async(event_id)
        changed = False
        for item in record.files:
            before_url = item.signedDownloadUrl
            before_state = item.ossSyncState
            self.ensure_download_url(event_id, item, force=force)
            if item.signedDownloadUrl != before_url or item.ossSyncState != before_state:
                changed = True
        if changed:
            await self.store.persist_files_async(event_id, record)
        return list(record.files)

    def ensure_download_urls_for_event(
        self,
        event_id: str,
        *,
        force: bool = False,
    ) -> list[FileItem]:
        return run_async(
            self.ensure_download_urls_for_event_async(event_id, force=force)
        )

    # Backward-compatible aliases (deprecated)
    ensure_signed_download = ensure_download_url
    ensure_signed_downloads_for_event_async = ensure_download_urls_for_event_async
    ensure_signed_downloads_for_event = ensure_download_urls_for_event

    async def create_file(
        self,
        event_id: str,
        filename: str,
        content: bytes,
        author: str,
        mime_type: str | None = None,
    ) -> FileItem:
        record = self._visible_record(event_id)
        item = await self._create_file_entry(
            event_id, filename, content, author, mime_type
        )
        record.files.append(item)
        self.ensure_download_url(event_id, item)
        await self.store.persist_files_async(event_id, record)
        return item

    async def broadcast_files_updated(
        self, event_id: str, *, record: EventRecord | None = None
    ) -> None:
        from linli_workbench.services.file_views import file_items_for_api

        event_record = record or await self._visible_record_async(event_id)
        payload = [
            f.model_dump(by_alias=True)
            for f in file_items_for_api(event_id, event_record.files)
        ]
        await get_ws_manager().broadcast(event_id, "files.updated", payload)

    async def _audit_oss_upload_failed(
        self,
        event_id: str,
        *,
        file_id: str,
        object_key: str,
        error: str,
    ) -> None:
        record = await self._visible_record_async(event_id)
        await self.store.append_audit_entry_async(
            event_id,
            record,
            AuditLogRecord(
                action="file.oss_upload_failed",
                at=now_datetime(),
                payload={
                    "fileId": file_id,
                    "objectKey": object_key,
                    "error": error[:500],
                },
            ),
        )

    async def _wait_for_persisted_file(
        self, event_id: str, file_id: str
    ) -> FileItem | None:
        for _ in range(40):
            record = await self.store.require_async(event_id)
            item, _ = self._locate_file_item(record, file_id)
            if item is not None:
                return item
            await asyncio.sleep(0.05)
        return None

    async def _persist_file_item_after_oss(
        self,
        event_id: str,
        record: EventRecord,
        item: FileItem,
        *,
        staged: bool,
    ) -> None:
        if staged:
            await self.store.persist_staged_file_async(event_id, item)
            return
        await self.store.persist_file_item_async(event_id, item, record=record)

    async def _upload_to_oss_and_finalize(
        self,
        event_id: str,
        file_id: str,
        content: bytes,
        *,
        object_key: str,
    ) -> None:
        settings = get_settings()
        if not settings.oss_enabled:
            return

        await self._wait_for_persisted_file(event_id, file_id)

        max_retries = max(1, settings.oss_upload_max_retries)
        delay = 1.0
        last_error = "oss_upload_failed"

        for attempt in range(max_retries):
            try:
                self.blobs.put_object(object_key, content)
                if self.blobs.load_object(object_key) is None:
                    raise RuntimeError("OSS object not readable after upload")

                record = await self.store.require_async(event_id)
                item, staged = self._locate_file_item(record, file_id)
                if item is None:
                    raise RuntimeError("file record missing after OSS upload")

                item.ossSyncState = "ready"
                self.ensure_download_url(event_id, item, force=True)
                if not item.signedDownloadUrl:
                    raise RuntimeError("OSS public URL generation failed")

                await self._persist_file_item_after_oss(
                    event_id, record, item, staged=staged
                )
                self.blobs.delete_local_staging(event_id, file_id, filename=item.name)
                metrics.inc("file.oss_uploads.total", status="ok")
                from linli_workbench.services.file_views import is_screenshot_access_file

                if is_screenshot_access_file(item):
                    await self._broadcast_screenshot_access_updated(event_id, item)
                return
            except Exception as exc:
                last_error = str(exc)
                if attempt < max_retries - 1:
                    await asyncio.sleep(delay)
                    delay *= 2

        record = await self.store.require_async(event_id)
        item, staged = self._locate_file_item(record, file_id)
        if item is not None:
            item.ossSyncState = "failed"
            await self._persist_file_item_after_oss(
                event_id, record, item, staged=staged
            )
        await self._audit_oss_upload_failed(
            event_id,
            file_id=file_id,
            object_key=object_key,
            error=last_error,
        )
        metrics.inc("file.oss_uploads.total", status="failed")
        alerts.emit(
            "oss_upload_failed",
            "文件异步 OSS 上传失败",
            eventId=event_id,
            fileId=file_id,
            error=last_error[:500],
        )

    async def _create_file_entry(
        self,
        event_id: str,
        filename: str,
        content: bytes,
        author: str,
        mime_type: str | None = None,
        *,
        source: str = "upload",
    ) -> FileItem:
        file_id = f"f-{event_id}-{int(asyncio.get_event_loop().time() * 1000)}"
        normalized_mime_type = mime_type or "application/octet-stream"
        settings = get_settings()
        object_key: str | None = None
        oss_sync_state: str | None = None
        if settings.oss_enabled:
            object_key = build_user_upload_object_key(
                event_id,
                file_id,
                filename,
                settings.oss_key_prefix,
            )
            oss_sync_state = "pending"
        item = FileItem(
            id=file_id,
            name=filename,
            who=author,
            when=now_datetime(),
            size=_format_size(len(content)),
            ext=_guess_ext(filename),  # type: ignore[arg-type]
            mimeType=normalized_mime_type,
            byteSize=len(content),
            source=source,  # type: ignore[arg-type]
            objectKey=object_key,
            ossSyncState=oss_sync_state,  # type: ignore[arg-type]
        )
        self.blobs.save_staging(event_id, file_id, content, filename=filename)
        if settings.oss_enabled and object_key:
            asyncio.create_task(
                self._upload_to_oss_and_finalize(
                    event_id,
                    file_id,
                    content,
                    object_key=object_key,
                )
            )
        return item

    def _delete_blob(
        self, event_id: str, file_id: str, *, item: FileItem | None = None
    ) -> None:
        self.blobs.delete_file(
            event_id,
            file_id,
            filename=item.name if item is not None else None,
            object_key=item.objectKey if item is not None else None,
        )

    def delete_all_for_event(self, event_id: str, record: EventRecord) -> None:
        seen: set[str] = set()
        for item in [*record.files, *record.staged_files]:
            if item.id in seen:
                continue
            seen.add(item.id)
            self._delete_blob(event_id, item.id, item=item)
        self.blobs.delete_event_files(event_id)

    async def download(self, event_id: str, file_id: str) -> FileDownload:
        item, content = await self.resolve_file_bytes(event_id, file_id)
        return FileDownload(
            item=item,
            content=content,
            media_type=item.mimeType or "application/octet-stream",
        )

    async def preview_text(self, event_id: str, file_id: str) -> TextPreview:
        item, content = await self.resolve_file_bytes(event_id, file_id)
        media_type = item.mimeType or "text/plain"
        if not self._is_text_previewable(item, media_type):
            raise UnsupportedMediaError()
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise UnsupportedMediaError(
                "文件不是有效的 UTF-8 文本，暂不支持在线预览"
            ) from exc
        return TextPreview(item=item, content=text, media_type=media_type)

    async def preview_pdf(self, event_id: str, file_id: str) -> FileDownload:
        item, content = await self.resolve_file_bytes(event_id, file_id)
        if item.ext != "pdf" and item.mimeType != "application/pdf":
            raise UnsupportedMediaError()
        # 上传时常见 application/octet-stream，浏览器 iframe 预览需要 application/pdf
        return FileDownload(item=item, content=content, media_type="application/pdf")

    def is_pdf_previewable(self, item: FileItem) -> bool:
        return item.ext == "pdf" or item.mimeType == "application/pdf"

    def is_image_previewable(self, item: FileItem) -> bool:
        mime = (item.mimeType or "").split(";", 1)[0].strip().lower()
        if mime.startswith("image/"):
            return True
        name = item.name.lower()
        return any(name.endswith(suffix) for suffix in _IMAGE_MIME_BY_SUFFIX)

    def is_text_previewable(self, item: FileItem) -> bool:
        return self._is_text_previewable(item, item.mimeType or "text/plain")

    async def preview_image(self, event_id: str, file_id: str) -> FileDownload:
        item, content = await self.resolve_file_bytes(event_id, file_id)
        if not self.is_image_previewable(item):
            raise UnsupportedMediaError()
        media_type = item.mimeType or _mime_from_filename(item.name) or "image/png"
        return FileDownload(item=item, content=content, media_type=media_type)

    async def resolve_file_bytes(
        self, event_id: str, file_id: str
    ) -> tuple[FileItem, bytes]:
        item = self.get_item(event_id, file_id)
        content: bytes | None = None

        prefer_oss = item.ossSyncState in (None, "ready")
        if item.objectKey and prefer_oss:
            content = self.blobs.load_object(item.objectKey)

        if content is None:
            content = self.blobs.load(
                event_id,
                file_id,
                filename=item.name,
                object_key=item.objectKey,
                prefer_oss=prefer_oss,
            )

        if content is None and item.artifactRef:
            content = await self._fetch_from_artifact_ref(item.artifactRef)

        if (
            content is None
            and item.source == "upload"
            and self._oss_sync_allows_public_url(item)
            and item.objectKey
        ):
            public_url = build_public_object_url(item.objectKey)
            if public_url:
                try:
                    content = await fetch_bytes_from_url(public_url)
                except Exception:
                    content = None

        if content is None:
            raise NotFoundError("文件内容不存在")
        return item, content

    async def _fetch_from_artifact_ref(self, artifact_ref: str) -> bytes | None:
        if artifact_ref.startswith("local:"):
            return await fetch_bytes_from_local_path(artifact_ref[len("local:") :])
        if artifact_ref.startswith("url:"):
            return await fetch_bytes_from_url(artifact_ref[len("url:") :])
        if artifact_ref.startswith("object:"):
            return self.blobs.load_object(artifact_ref[len("object:") :])
        return None

    def _is_text_previewable(self, item: FileItem, media_type: str) -> bool:
        normalized = media_type.split(";", 1)[0].strip().lower()
        return (
            item.ext == "txt"
            or normalized.startswith("text/")
            or normalized in _TEXT_MIME_TYPES
        )

    def _sanitize_filename(self, filename: str) -> str:
        cleaned = re.sub(r"[\\/:*?\"<>|]+", "-", filename).strip().strip(".")
        return cleaned or "交付物"


_file_service: FileService | None = None


def get_file_service() -> FileService:
    global _file_service
    if _file_service is None:
        _file_service = FileService()
    return _file_service


def reset_file_service() -> None:
    global _file_service
    _file_service = None
