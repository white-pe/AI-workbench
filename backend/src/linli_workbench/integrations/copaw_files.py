from __future__ import annotations

import asyncio
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

import httpx

from linli_workbench.core.config import get_settings
from linli_workbench.core.exceptions import AgentInvocationError, AppError


def workspace_path_from_artifact_ref(artifact_ref: str) -> str | None:
    if not artifact_ref.startswith("local:"):
        return None
    path = artifact_ref[len("local:") :].strip()
    return path or None


def normalize_workspace_path(
    local_path: str,
    *,
    require_browser_screenshots: bool = False,
) -> str:
    if get_settings().agent_backend == "agentscope":
        raise AppError("AgentScope 模式不支持 CoPaw 工作区文件", status_code=422)
    path = PurePosixPath(local_path.strip())
    workspace_root = PurePosixPath(get_settings().copaw_workspace_root.as_posix())

    if not local_path.strip() or not path.is_absolute() or ".." in path.parts:
        raise AppError("工作区文件路径无效", status_code=422)
    try:
        path.relative_to(workspace_root)
    except ValueError as exc:
        raise AppError("文件路径不属于 CoPaw 工作区", status_code=403) from exc

    if require_browser_screenshots:
        pairs = zip(path.parts, path.parts[1:])
        if ("browser", "screenshots") not in pairs:
            raise AppError("仅支持读取 browser/screenshots 下的图片", status_code=403)

    return str(path)


def workspace_file_exists(local_path: str) -> bool:
    try:
        normalized = normalize_workspace_path(local_path)
    except AppError:
        return False
    return Path(normalized).is_file()


def read_workspace_file_bytes(local_path: str) -> bytes:
    normalized = normalize_workspace_path(local_path)
    path = Path(normalized)
    if not path.is_file():
        raise NotFoundError_local(f"工作区文件不存在: {normalized}")
    return path.read_bytes()


class NotFoundError_local(FileNotFoundError):
    """Local workspace file missing; caught by fetch_bytes_from_local_path."""


def build_copaw_preview_url(local_path: str) -> str:
    settings = get_settings()
    base = (settings.qwenpaw_base_url or "").rstrip("/")
    if not settings.qwenpaw_enabled:
        raise AgentInvocationError("QwenPaw 未配置，无法拉取智能体工作区文件", status_code=503)

    prefix = settings.qwenpaw_file_preview_prefix or "/api/files/preview"
    if not prefix.startswith("/"):
        prefix = f"/{prefix}"
    path = local_path if local_path.startswith("/") else f"/{local_path}"
    return f"{base}{prefix}{path}"


def _auth_headers() -> dict[str, str]:
    token = get_settings().qwenpaw_auth_token
    if not token:
        return {}
    return {"Authorization": f"Bearer {token}"}


async def fetch_bytes_from_url(url: str, *, timeout_seconds: float = 120.0) -> bytes:
    headers = _auth_headers() if _is_copaw_url(url) else {}
    async with httpx.AsyncClient(timeout=httpx.Timeout(timeout_seconds, connect=10.0)) as client:
        resp = await client.get(url, headers=headers)
        if resp.status_code >= 400:
            raise AgentInvocationError(
                f"拉取文件失败 ({resp.status_code}): {resp.text[:200]}",
                status_code=resp.status_code,
            )
        return resp.content


async def _read_workspace_via_disk(local_path: str) -> bytes:
    return await asyncio.to_thread(read_workspace_file_bytes, local_path)


async def fetch_bytes_from_local_path(local_path: str) -> bytes:
    settings = get_settings()
    mode = (settings.copaw_files_read_mode or "local_first").strip().lower()

    if mode == "local_first":
        if workspace_file_exists(local_path):
            try:
                return await _read_workspace_via_disk(local_path)
            except NotFoundError_local:
                pass
        try:
            url = build_copaw_preview_url(local_path)
            return await fetch_bytes_from_url(url)
        except AgentInvocationError:
            if workspace_file_exists(local_path):
                return await _read_workspace_via_disk(local_path)
            raise

    if mode == "local_only":
        return await _read_workspace_via_disk(local_path)

    url = build_copaw_preview_url(local_path)
    return await fetch_bytes_from_url(url)


def _is_copaw_url(url: str) -> bool:
    settings = get_settings()
    base = settings.qwenpaw_base_url
    if not settings.qwenpaw_enabled:
        return False
    parsed_base = urlparse(base.rstrip("/"))
    parsed_url = urlparse(url)
    return parsed_url.netloc == parsed_base.netloc
