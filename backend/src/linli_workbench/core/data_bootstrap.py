from __future__ import annotations

from pathlib import Path

from linli_workbench.core.config import catalog_dir, catalog_managers_file, get_settings


def bootstrap_managers_catalog() -> bool:
    """Refresh data/managers.json from catalog/managers.json on every startup."""
    settings = get_settings()
    if settings.agent_backend == "agentscope":
        source = catalog_dir() / "managers.agentscope.json"
        return _install_catalog(source, settings.managers_file)
    dest = settings.managers_file
    source = catalog_managers_file()
    return _install_catalog(source, dest)


def bootstrap_agentscope_catalog() -> None:
    settings = get_settings()
    _install_catalog(catalog_dir() / "agents.agentscope.json", settings.agents_file)


def _install_catalog(source: Path, dest: Path) -> bool:
    if not source.is_file():
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    source_text = source.read_text(encoding="utf-8")
    if dest.exists() and dest.read_text(encoding="utf-8") == source_text:
        return False
    dest.write_text(source_text, encoding="utf-8")
    return True
