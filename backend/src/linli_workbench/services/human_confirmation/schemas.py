from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class HumanConfirmationCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    recipient_email: str = Field(alias="recipientEmail", min_length=3, max_length=254)
    recipient_name: str = Field(default="验收负责人", alias="recipientName", min_length=1, max_length=60)
    subject: str | None = Field(default=None, max_length=160)
    note: str | None = Field(default=None, max_length=2000)
    attach_files: bool = Field(default=True, alias="attachFiles")

    @field_validator("recipient_email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        normalized = value.strip()
        if not _EMAIL_PATTERN.fullmatch(normalized):
            raise ValueError("请输入有效的收件邮箱地址")
        return normalized

    @field_validator("recipient_name")
    @classmethod
    def strip_recipient_name(cls, value: str) -> str:
        return value.strip()


class HumanConfirmationDelivery(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    event_id: str = Field(alias="eventId")
    recipient_email: str = Field(alias="recipientEmail")
    recipient_name: str = Field(alias="recipientName")
    subject: str
    status: Literal["sent", "failed"]
    trigger: Literal["manual", "automatic"] = "manual"
    workflow_run_id: str | None = Field(default=None, alias="workflowRunId")
    source_node_id: str | None = Field(default=None, alias="sourceNodeId")
    requested_at: str = Field(alias="requestedAt")
    sent_at: str | None = Field(default=None, alias="sentAt")
    attachment_names: list[str] = Field(default_factory=list, alias="attachmentNames")
    skipped_attachment_names: list[str] = Field(default_factory=list, alias="skippedAttachmentNames")
    error: str | None = None
