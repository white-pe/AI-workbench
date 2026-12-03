from __future__ import annotations

import json
from pathlib import Path

from linli_workbench.core.config import get_settings
from linli_workbench.schemas.agent import ManagerCatalogItem


class JsonFileManagerRepository:
    def __init__(self, managers_file: Path | None = None) -> None:
        settings = get_settings()
        self.managers_file = managers_file or settings.managers_file
        self.managers_file.parent.mkdir(parents=True, exist_ok=True)

    def load_all(self) -> list[ManagerCatalogItem]:
        if not self.managers_file.exists():
            return []
        raw = json.loads(self.managers_file.read_text(encoding="utf-8"))
        return [ManagerCatalogItem.model_validate(m) for m in raw.get("managers", [])]

    def save_all(self, managers: list[ManagerCatalogItem]) -> None:
        payload = {
            "managers": [
                manager.model_dump(by_alias=True, exclude_none=True)
                for manager in managers
            ]
        }
        tmp = self.managers_file.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self.managers_file)
