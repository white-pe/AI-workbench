from __future__ import annotations

from typing import Any

from linli_workbench.integrations.copaw_files import workspace_path_from_artifact_ref
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.workbench import MessageAgent, StreamPart


def stream_part_references_path(part: StreamPart, local_path: str) -> bool:
    return any(
        value_references_path(value, local_path)
        for value in (part.content, part.toolInput, part.toolOutput)
    )


def value_references_path(value: Any, local_path: str) -> bool:
    if isinstance(value, str):
        return local_path in value
    if isinstance(value, dict):
        return any(value_references_path(item, local_path) for item in value.values())
    if isinstance(value, (list, tuple)):
        return any(value_references_path(item, local_path) for item in value)
    return False


def stream_part_references_artifact_ref(part: StreamPart, artifact_ref: str) -> bool:
    local_path = workspace_path_from_artifact_ref(artifact_ref)
    if local_path:
        return stream_part_references_path(part, local_path)
    return any(
        value_references_path(value, artifact_ref)
        for value in (part.content, part.toolInput, part.toolOutput)
    )


def event_references_workspace_path(record: EventRecord, local_path: str) -> bool:
    candidates = {local_path}
    return any(
        stream_part_references_path(part, candidate)
        for message in record.messages
        if isinstance(message, MessageAgent)
        for part in message.streamParts
        for candidate in candidates
    )


def event_references_artifact_ref(record: EventRecord, artifact_ref: str) -> bool:
    local_path = workspace_path_from_artifact_ref(artifact_ref)
    if local_path and event_references_workspace_path(record, local_path):
        return True
    return any(
        stream_part_references_artifact_ref(part, artifact_ref)
        for message in record.messages
        if isinstance(message, MessageAgent)
        for part in message.streamParts
    )
