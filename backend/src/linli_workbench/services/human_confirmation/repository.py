from __future__ import annotations

import json
from pathlib import Path

from linli_workbench.services.human_confirmation.schemas import HumanConfirmationDelivery


class HumanConfirmationRepository:
    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def list_for_event(self, event_id: str) -> list[HumanConfirmationDelivery]:
        path = self._path(event_id)
        if not path.exists():
            return []
        items = json.loads(path.read_text(encoding="utf-8"))
        return [HumanConfirmationDelivery.model_validate(item) for item in items]

    def save(self, delivery: HumanConfirmationDelivery) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        items = self.list_for_event(delivery.event_id)
        items.append(delivery)
        self._path(delivery.event_id).write_text(
            json.dumps(
                [item.model_dump(by_alias=True) for item in items],
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    def _path(self, event_id: str) -> Path:
        safe_id = Path(event_id).name
        return self.directory / f"{safe_id}.json"
