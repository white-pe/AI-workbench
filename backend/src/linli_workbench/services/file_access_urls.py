from __future__ import annotations

from urllib.parse import quote, urlencode

from linli_workbench.core.config import get_settings
from linli_workbench.services.agent_file_access_token import issue_agent_file_access_token


def _api_base() -> str:
    settings = get_settings()
    return f"{settings.linli_api_internal_base_url.rstrip('/')}{settings.api_prefix.rstrip('/')}"


def file_access_url_by_id(event_id: str, file_id: str, *, disposition: str | None = None) -> str:
    base = f"{_api_base()}/events/{quote(event_id, safe='')}/files/{quote(file_id, safe='')}/access"
    if disposition:
        return f"{base}?disposition={quote(disposition, safe='')}"
    return base


def agent_file_access_url_by_id(event_id: str, file_id: str, *, disposition: str | None = None) -> str:
    """Workbench file access URL with short-lived agentToken for CoPaw HTTP GET."""
    base = file_access_url_by_id(event_id, file_id, disposition=disposition)
    token = issue_agent_file_access_token(event_id, file_id)
    if not token:
        return base
    query: dict[str, str] = {"agentToken": token}
    if disposition:
        query["disposition"] = disposition
    separator = "&" if "?" in base else "?"
    return f"{base}{separator}{urlencode(query)}"


def file_access_url_by_artifact_ref(event_id: str, artifact_ref: str) -> str:
    return (
        f"{_api_base()}/events/{quote(event_id, safe='')}/files/access"
        f"?artifactRef={quote(artifact_ref, safe='')}"
    )


def file_access_url_by_path(event_id: str, path: str) -> str:
    return (
        f"{_api_base()}/events/{quote(event_id, safe='')}/files/access"
        f"?path={quote(path, safe='')}"
    )


def file_access_url_for_item(event_id: str, file_id: str) -> str:
    return file_access_url_by_id(event_id, file_id)
