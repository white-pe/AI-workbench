from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class BusinessWrite(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    operation: str
    data_source_id: str = Field(alias="dataSourceId")
    idempotency_key: str = Field(alias="idempotencyKey")
    payload: dict[str, Any] = Field(default_factory=dict)
