from __future__ import annotations

from fastapi import Request

from linli_workbench.core.exceptions import AppError
from linli_workbench.core.request_context import get_current_user_id
from linli_workbench.services.agent_file_access_token import verify_agent_file_access_token


def require_user_id() -> int:
    user_id = get_current_user_id()
    if user_id is None:
        raise AppError("缺少用户身份，请传 X-Linli-User-Id（数值）", status_code=401)
    return user_id


def require_user_or_agent_file_token(
    request: Request,
    event_id: str,
    file_id: str,
) -> None:
    token = request.query_params.get("agentToken") or request.query_params.get("agent_token")
    if token and verify_agent_file_access_token(token.strip(), event_id, file_id):
        return
    require_user_id()
