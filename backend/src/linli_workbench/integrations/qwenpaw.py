from __future__ import annotations

import json
import logging
from typing import AsyncIterator

import httpx
from pydantic import BaseModel

from linli_workbench.core.config import get_settings
from linli_workbench.core.exceptions import AgentInvocationError
from linli_workbench.domain.agent_stream import AgentStreamEvent

logger = logging.getLogger(__name__)


def is_terminal_sse_payload(data: dict) -> bool:
    """True only when the full CoPaw/QwenPaw response has finished.

    Tool-call progress chunks may carry status=completed; those must not close the stream.
    """
    status = data.get("status")
    if status not in ("completed", "failed"):
        return False
    return data.get("object") == "response"


class SseChatEvent:
    def __init__(self, data: dict, message_types: dict[str, str] | None = None) -> None:
        self.data = data
        self.message_types = message_types or {}
        self.status = data.get("status", "")
        self.stream_events = self._extract_stream_events(data)
        self.output_text = "".join(event.text for event in self.stream_events if event.type == "text")

    def _extract_stream_events(self, data: dict) -> list[AgentStreamEvent]:
        events: list[AgentStreamEvent] = []
        thought = self._first_string(data, ("reasoning_content", "thought", "thinking"))
        if thought:
            events.append(
                AgentStreamEvent(
                    type="thought",
                    delta=thought,
                    title="思考",
                    status="running",
                    raw=data,
                )
            )

        content_event = self._extract_content_stream_event(data)
        if content_event is not None:
            events.append(content_event)

        tool_event = self._extract_tool_stream_event(data)
        if tool_event is not None:
            events.append(tool_event)

        if data.get("status") == "failed":
            events.append(
                AgentStreamEvent(
                    type="error",
                    delta=str(data.get("error") or data.get("message") or "QwenPaw Agent 执行失败"),
                    status="error",
                    raw=data,
                )
            )
        return events

    def _extract_content_stream_event(self, data: dict) -> AgentStreamEvent | None:
        kind = self._content_event_kind(data)
        text = data.get("text")
        if kind is None or not isinstance(text, str) or not text:
            return None

        is_snapshot = data.get("delta") is not True and data.get("status") == "completed"
        status = "done" if is_snapshot else "running"
        return AgentStreamEvent(
            type=kind,
            delta=None if is_snapshot else text,
            snapshot=text if is_snapshot else None,
            title="思考" if kind == "thought" else None,
            status=status,
            raw=data,
        )

    def _extract_tool_stream_event(self, data: dict) -> AgentStreamEvent | None:
        if data.get("object") != "content" or data.get("type") != "data":
            return None
        payload = data.get("data")
        if not isinstance(payload, dict):
            return None

        message_type = self._message_type_for_content(data)
        status = "done" if data.get("status") == "completed" else "running"
        if message_type == "plugin_call":
            return AgentStreamEvent(
                type="tool_call",
                title="工具调用",
                tool_name=self._first_string_in(payload, ("name", "tool_name")),
                tool_input=self._parse_tool_arguments(payload.get("arguments")),
                status=status,
                raw=data,
            )
        if message_type == "plugin_call_output":
            return AgentStreamEvent(
                type="tool_result",
                title="工具结果",
                tool_name=self._first_string_in(payload, ("name", "tool_name")),
                tool_output=payload.get("output"),
                status=status,
                raw=data,
            )
        return None

    def _content_event_kind(self, data: dict) -> str | None:
        if data.get("object") != "content" or data.get("type") != "text":
            return None
        message_type = self._message_type_for_content(data)
        if message_type == "reasoning":
            return "thought"
        if message_type in (None, "message"):
            return "text"
        return None

    def _message_type_for_content(self, data: dict) -> str | None:
        msg_id = data.get("msg_id")
        return self.message_types.get(msg_id) if isinstance(msg_id, str) else None

    def _first_string(self, data: dict, keys: tuple[str, ...]) -> str:
        value = self._first_value(data, keys)
        return value if isinstance(value, str) else ""

    def _first_value(self, data: dict, keys: tuple[str, ...]):
        for key in keys:
            if key in data and data[key]:
                return data[key]
        output = data.get("output")
        if isinstance(output, dict):
            for key in keys:
                if key in output and output[key]:
                    return output[key]
            content = output.get("content") or []
        elif isinstance(output, list):
            content = output
        else:
            content = []
        for block in self._content_blocks(content):
            if not isinstance(block, dict):
                continue
            for key in keys:
                if key in block and block[key]:
                    return block[key]
        return None

    @staticmethod
    def _first_string_in(data: dict, keys: tuple[str, ...]) -> str | None:
        for key in keys:
            value = data.get(key)
            if isinstance(value, str) and value:
                return value
        return None

    @staticmethod
    def _parse_tool_arguments(value):
        if not isinstance(value, str):
            return value
        stripped = value.strip()
        if not stripped:
            return None
        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            return value

    @staticmethod
    def _content_blocks(content: list) -> list[dict]:
        blocks: list[dict] = []
        for item in content:
            if not isinstance(item, dict):
                continue
            nested = item.get("content")
            if isinstance(nested, list):
                blocks.extend(block for block in nested if isinstance(block, dict))
            else:
                blocks.append(item)
        return blocks


class CopawAgentListItem(BaseModel):
    id: str
    name: str
    description: str = ""
    workspace_dir: str = ""
    enabled: bool = True

    model_config = {"populate_by_name": True}


def _describe_request_error(exc: httpx.RequestError) -> str:
    message = str(exc).strip()
    if message:
        return f"{type(exc).__name__}: {message}"
    request = exc.request
    if request is not None:
        return f"{type(exc).__name__} {request.method} {request.url}"
    return f"{type(exc).__name__}({exc!r})"


class QwenPawClient:
    def __init__(self) -> None:
        self.settings = get_settings()

    def _auth_headers(self) -> dict[str, str]:
        headers: dict[str, str] = {}
        token = self.settings.qwenpaw_auth_token
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    async def list_agents(self) -> list[CopawAgentListItem]:
        base = self.settings.qwenpaw_base_url
        if not base:
            raise AgentInvocationError("QwenPaw 未配置", status_code=503)

        url = f"{base.rstrip('/')}/api/agents"
        timeout = httpx.Timeout(30.0, connect=10.0)
        logger.info("请求 CoPaw 智能体列表 url=%s timeout=connect=10s,read=30s", url)
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.get(url, headers=self._auth_headers())
        except httpx.TimeoutException as exc:
            detail = f"请求超时（connect=10s, read=30s）: {_describe_request_error(exc)}"
            logger.warning("CoPaw 智能体列表请求超时 url=%s %s", url, detail, exc_info=True)
            raise AgentInvocationError(
                f"QwenPaw 获取智能体列表失败: {detail}",
                status_code=504,
            ) from exc
        except httpx.RequestError as exc:
            detail = _describe_request_error(exc)
            logger.warning("CoPaw 智能体列表网络错误 url=%s %s", url, detail, exc_info=True)
            raise AgentInvocationError(
                f"QwenPaw 获取智能体列表失败: {detail}",
                status_code=502,
            ) from exc

        if resp.status_code >= 400:
            body_preview = resp.text[:500]
            logger.warning(
                "CoPaw 智能体列表 HTTP 错误 url=%s status=%s body=%s",
                url,
                resp.status_code,
                body_preview,
            )
            raise AgentInvocationError(
                f"QwenPaw 获取智能体列表失败 ({resp.status_code}): {resp.text[:200]}",
                status_code=resp.status_code,
            )
        try:
            data = resp.json()
        except json.JSONDecodeError as exc:
            body_preview = resp.text[:500]
            logger.warning(
                "CoPaw 智能体列表响应非 JSON url=%s status=%s body=%s",
                url,
                resp.status_code,
                body_preview,
                exc_info=True,
            )
            raise AgentInvocationError("QwenPaw 智能体列表响应格式无效（非 JSON）", status_code=502) from exc
        raw_agents = data.get("agents", data) if isinstance(data, dict) else data
        if not isinstance(raw_agents, list):
            logger.warning(
                "CoPaw 智能体列表响应格式无效 url=%s payload_type=%s",
                url,
                type(raw_agents).__name__,
            )
            raise AgentInvocationError("QwenPaw 智能体列表响应格式无效", status_code=502)
        try:
            agents = [CopawAgentListItem.model_validate(item) for item in raw_agents]
        except Exception as exc:
            logger.warning(
                "CoPaw 智能体列表条目校验失败 url=%s count=%d",
                url,
                len(raw_agents),
                exc_info=True,
            )
            raise AgentInvocationError(
                f"QwenPaw 智能体列表条目校验失败: {exc}",
                status_code=502,
            ) from exc
        logger.info("CoPaw 智能体列表获取成功 url=%s count=%d", url, len(agents))
        return agents

    async def chat_stream(
        self,
        *,
        agent_id: str,
        text: str,
        session_id: str | None = None,
        user_id: str | None = None,
        channel: str | None = None,
    ) -> AsyncIterator[SseChatEvent]:
        base = self.settings.qwenpaw_base_url
        if not base:
            raise AgentInvocationError("QwenPaw 未配置", status_code=503)

        url = f"{base.rstrip('/')}/api/console/chat"
        headers = {
            "Content-Type": "application/json",
            "X-Agent-Id": agent_id,
        }
        headers.update(self._auth_headers())

        body = {
            "input": [
                {
                    "role": "user",
                    "content": [{"type": "text", "text": text}],
                }
            ],
            "session_id": session_id,
            "user_id": user_id,
            "channel": channel or self.settings.qwenpaw_default_channel,
        }

        async with httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=10.0)) as client:
            async with client.stream("POST", url, json=body, headers=headers) as resp:
                if resp.status_code >= 400:
                    detail = await resp.aread()
                    raise AgentInvocationError(
                        f"QwenPaw 调用失败 ({resp.status_code}): {detail.decode()[:200]}",
                        status_code=resp.status_code,
                    )
                message_types: dict[str, str] = {}
                async for line in resp.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if not payload:
                        continue
                    try:
                        data = json.loads(payload)
                    except json.JSONDecodeError:
                        logger.debug("忽略非法 QwenPaw SSE 行: %s", payload)
                        continue
                    if data.get("object") == "message":
                        msg_id = data.get("id")
                        msg_type = data.get("type")
                        if isinstance(msg_id, str) and isinstance(msg_type, str):
                            message_types[msg_id] = msg_type
                    event = SseChatEvent(data, message_types=message_types)
                    yield event
                    if is_terminal_sse_payload(data):
                        if data.get("status") == "failed":
                            raise AgentInvocationError("QwenPaw Agent 执行失败")
                        break

    async def chat(
        self,
        *,
        agent_id: str,
        text: str,
        session_id: str | None = None,
        user_id: str | None = None,
        channel: str | None = None,
    ) -> str:
        collected = ""
        async for event in self.chat_stream(
            agent_id=agent_id,
            text=text,
            session_id=session_id,
            user_id=user_id,
            channel=channel,
        ):
            if event.output_text:
                collected = self._merge_stream_text(collected, event.output_text)
        return collected or "（无文本输出）"

    @staticmethod
    def _merge_stream_text(current: str, chunk: str) -> str:
        if not current:
            return chunk
        if chunk.startswith(current):
            return chunk
        if current.endswith(chunk):
            return current
        return current + chunk
