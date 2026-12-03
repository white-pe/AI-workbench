from __future__ import annotations

from pydantic import BaseModel


def api_dict(model: BaseModel) -> dict:
    """Serialize API/WS payloads with camelCase aliases."""
    return model.model_dump(by_alias=True, mode="json")
