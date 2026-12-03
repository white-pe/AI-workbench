from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class NotificationItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    event_id: str = Field(alias="eventId")
    pending_action_id: str = Field(alias="pendingActionId")
    kind: str
    title: str
    summary: str
    email_status: str = Field(alias="emailStatus")
    read: bool
    created_at: str = Field(alias="createdAt")
    read_at: str | None = Field(default=None, alias="readAt")


class NotificationListResponse(BaseModel):
    items: list[NotificationItem]
    unread_count: int = Field(alias="unreadCount")


class UserSettingsView(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    user_id: int | None = Field(default=None, alias="userId")
    nick_name: str | None = Field(default=None, alias="nickName")
    email: str | None = None
    tenant_id: str | None = Field(default=None, alias="tenantId")
    dept_id: int | None = Field(default=None, alias="deptId")
    notify_email_enabled: bool = Field(default=False, alias="notifyEmailEnabled")
    notify_collab_email_enabled: bool = Field(default=False, alias="notifyCollabEmailEnabled")
    notify_web_enabled: bool = Field(default=True, alias="notifyWebEnabled")


class UserSettingsPatch(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    notify_email_enabled: bool | None = Field(default=None, alias="notifyEmailEnabled")
    notify_collab_email_enabled: bool | None = Field(default=None, alias="notifyCollabEmailEnabled")
    notify_web_enabled: bool | None = Field(default=None, alias="notifyWebEnabled")
