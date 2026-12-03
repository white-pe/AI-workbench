from __future__ import annotations

import json
from pathlib import Path

from linli_workbench.core.config import get_settings
from linli_workbench.schemas.agent import AgentCatalogItem


class JsonFileAgentRepository:
    def __init__(self, agents_file: Path | None = None) -> None:
        settings = get_settings()
        self.agents_file = agents_file or settings.agents_file
        self.agents_file.parent.mkdir(parents=True, exist_ok=True)

    def load_all(self) -> list[AgentCatalogItem]:
        if not self.agents_file.exists():
            return []
        raw = json.loads(self.agents_file.read_text(encoding="utf-8"))
        return [AgentCatalogItem.model_validate(a) for a in raw.get("agents", [])]

    def save_all(self, agents: list[AgentCatalogItem]) -> None:
        payload = {
            "agents": [
                agent.model_dump(by_alias=True, exclude_none=True)
                for agent in agents
            ]
        }
        tmp = self.agents_file.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self.agents_file)
