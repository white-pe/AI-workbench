from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class UserSummary(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    user_id: int = Field(alias="userId")
    nick_name: str = Field(alias="nickName")
    email: str | None = None
    dept_id: int | None = Field(default=None, alias="deptId")


class UserListResponse(BaseModel):
    items: list[UserSummary]
