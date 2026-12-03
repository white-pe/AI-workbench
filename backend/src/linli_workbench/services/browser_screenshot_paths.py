from __future__ import annotations

import json
import re
from typing import Any

from linli_workbench.schemas.workbench import StreamPart

SCREENSHOT_PATH_PATTERN = re.compile(
    r"/[^\s\"'`<>]*/browser/screenshots/[^\s\"'`<>]+\.(?:gif|jpe?g|png|webp)",
    re.IGNORECASE,
)

WORKSPACE_SCREENSHOT_PATH_PATTERN = re.compile(
    r"/[^\s\"'`<>]*/\.copaw/workspaces/[^\s\"'`<>]+\.(?:gif|jpe?g|png|webp)",
    re.IGNORECASE,
)

IMAGE_EXTENSIONS = frozenset({".gif", ".jpeg", ".jpg", ".png", ".webp"})


def is_browser_tool_name(tool_name: str | None) -> bool:
    if not tool_name:
        return False
    normalized = tool_name.strip().lower()
    return normalized in {"browser_use", "browser"} or "browser" in normalized


def browser_tool_action(tool_input: Any) -> str | None:
    if not isinstance(tool_input, dict):
        return None
    action = tool_input.get("action")
    if isinstance(action, str):
        return action.strip().lower()
    return None


def is_browser_screenshot_action(part: StreamPart) -> bool:
    if not is_browser_tool_name(part.toolName):
        return False
    return browser_tool_action(part.toolInput) == "screenshot"


def _unique_paths(paths: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for path in paths:
        if path in seen:
            continue
        seen.add(path)
        ordered.append(path)
    return ordered


def _paths_from_parsed_json(value: dict[str, Any]) -> list[str]:
    paths: list[str] = []
    path_value = value.get("path")
    if isinstance(path_value, str) and path_value.strip():
        paths.append(path_value.strip())
    message = value.get("message")
    if isinstance(message, str):
        paths.extend(SCREENSHOT_PATH_PATTERN.findall(message))
        paths.extend(WORKSPACE_SCREENSHOT_PATH_PATTERN.findall(message))
    return paths


def screenshot_paths_from_value(value: Any, depth: int = 0, *, browser_tool: bool = False) -> list[str]:
    if depth > 6 or value is None:
        return []
    if isinstance(value, str):
        matches = SCREENSHOT_PATH_PATTERN.findall(value)
        if browser_tool:
            matches.extend(WORKSPACE_SCREENSHOT_PATH_PATTERN.findall(value))
        stripped = value.strip()
        if (stripped.startswith("{") or stripped.startswith("[")) and len(stripped) < 100_000:
            try:
                parsed = json.loads(stripped)
                return _unique_paths(
                    [
                        *matches,
                        *screenshot_paths_from_value(parsed, depth + 1, browser_tool=browser_tool),
                    ]
                )
            except json.JSONDecodeError:
                return matches
        return matches
    if isinstance(value, list):
        paths: list[str] = []
        for item in value:
            paths.extend(screenshot_paths_from_value(item, depth + 1, browser_tool=browser_tool))
        return paths
    if isinstance(value, dict):
        paths = _paths_from_parsed_json(value) if browser_tool else []
        for item in value.values():
            paths.extend(screenshot_paths_from_value(item, depth + 1, browser_tool=browser_tool))
        return paths
    return []


def is_browser_screenshot_stream_part(
    part: StreamPart,
    sibling_parts: list[StreamPart] | None = None,
) -> bool:
    if is_browser_screenshot_action(part):
        return True
    if part.type != "tool_result" or not is_browser_tool_name(part.toolName):
        return False
    call_id = part.toolCallId
    if not call_id:
        return False
    for candidate in sibling_parts or []:
        if candidate.type != "tool_call" or candidate.toolCallId != call_id:
            continue
        if is_browser_screenshot_action(candidate):
            return True
    return False


def collect_screenshot_paths_from_part(
    part: StreamPart,
    *,
    sibling_parts: list[StreamPart] | None = None,
) -> list[str]:
    if is_browser_tool_name(part.toolName) and not is_browser_screenshot_stream_part(
        part, sibling_parts
    ):
        return []
    browser_tool = is_browser_tool_name(part.toolName)
    seen: set[str] = set()
    paths: list[str] = []
    for payload in (part.toolInput, part.toolOutput, part.content):
        for path in screenshot_paths_from_value(payload, browser_tool=browser_tool):
            if path in seen:
                continue
            seen.add(path)
            paths.append(path)
    return paths


def collect_screenshot_paths_from_parts(parts: list[StreamPart]) -> list[str]:
    seen: set[str] = set()
    paths: list[str] = []
    for part in parts:
        for path in collect_screenshot_paths_from_part(part):
            if path in seen:
                continue
            seen.add(path)
            paths.append(path)
    return paths
