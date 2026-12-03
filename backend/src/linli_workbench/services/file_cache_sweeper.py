from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from linli_workbench.core.config import get_settings
from linli_workbench.persistence.file_blob_store import get_blob_store, get_local_blob_store
from linli_workbench.persistence.memory_store import get_store
from linli_workbench.schemas.workbench import FileItem
from linli_workbench.services.file_service import get_file_service

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class FileCacheSweepStats:
    orphans_removed: int = 0
    ready_staging_removed: int = 0
    skipped_pending_or_failed: int = 0


def _file_id_from_blob_path(path: Path) -> str:
    return path.name[: -len(".bin")] if path.name.endswith(".bin") else path.stem


def _find_file_item(record_files: list[FileItem], file_id: str) -> FileItem | None:
    return next((item for item in record_files if item.id == file_id), None)


def _oss_ready_for_cleanup(event_id: str, item: FileItem) -> bool:
    settings = get_settings()
    if not settings.oss_enabled or not item.objectKey:
        return False
    if item.ossSyncState == "failed":
        return False
    if item.ossSyncState == "pending":
        return False
    blobs = get_blob_store()
    if blobs.load_object(item.objectKey) is None:
        return False
    service = get_file_service()
    service.ensure_download_url(event_id, item, force=True)
    return bool(item.signedDownloadUrl)


async def sweep_local_file_cache() -> FileCacheSweepStats:
    settings = get_settings()
    files_dir = settings.files_dir
    if not files_dir.exists():
        return FileCacheSweepStats()

    store = get_store()
    blobs = get_blob_store()
    orphans_removed = 0
    ready_staging_removed = 0
    skipped_pending_or_failed = 0

    for event_dir in sorted(files_dir.iterdir()):
        if not event_dir.is_dir():
            continue
        event_id = event_dir.name
        record = await store.get_async(event_id)
        all_items: list[FileItem] = []
        if record is not None:
            all_items = [*record.files, *record.staged_files]

        for blob_path in sorted(event_dir.glob("*.bin")):
            file_id = _file_id_from_blob_path(blob_path)
            if record is None:
                blob_path.unlink(missing_ok=True)
                orphans_removed += 1
                continue

            item = _find_file_item(all_items, file_id)
            if item is None:
                blob_path.unlink(missing_ok=True)
                orphans_removed += 1
                continue

            if item.ossSyncState in ("pending", "failed"):
                skipped_pending_or_failed += 1
                continue

            if not settings.oss_enabled:
                skipped_pending_or_failed += 1
                continue

            if _oss_ready_for_cleanup(event_id, item):
                blobs.delete_local_staging(event_id, file_id, filename=item.name)
                ready_staging_removed += 1

    if orphans_removed or ready_staging_removed:
        logger.info(
            "file cache sweep: orphans_removed=%s ready_staging_removed=%s skipped=%s",
            orphans_removed,
            ready_staging_removed,
            skipped_pending_or_failed,
        )
    return FileCacheSweepStats(
        orphans_removed=orphans_removed,
        ready_staging_removed=ready_staging_removed,
        skipped_pending_or_failed=skipped_pending_or_failed,
    )


def list_local_staging_paths() -> list[Path]:
    local = get_local_blob_store()
    root = local.files_dir
    if not root.exists():
        return []
    return sorted(root.glob("*/*.bin"))
