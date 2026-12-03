from __future__ import annotations

import hashlib
import shutil
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Literal

from linli_workbench.integrations.copaw_agent_filters import (
    filter_manager_agents,
    filter_worker_agents,
    is_builtin_agent,
    manager_qwenpaw_ids,
    resolve_workspace_dir,
)
from linli_workbench.core.config import copaw_skills_dir
from linli_workbench.integrations.qwenpaw import CopawAgentListItem
from linli_workbench.persistence.manager_repository import JsonFileManagerRepository
from linli_workbench.services.protocol_prompt import ProtocolRole, skill_dir_name

common_skills_dir = copaw_skills_dir

SyncRoleMode = Literal["worker", "manager", "manager_converter", "all"]
SyncSkillKey = ProtocolRole | Literal["mineru_file_parse", "linli_workbench_worker"]

SKILL_POOL_AGENT_ID = "skill_pool"
MINERU_SKILL_NAME = "mineru_file_parse"
WORKER_SKILL_NAME = "linli_workbench_worker"

_MANIFEST_SKIP_NAMES = frozenset({".DS_Store"})


class SkillSyncOutcome(StrEnum):
    UPDATED = "updated"
    UNCHANGED = "unchanged"
    WOULD_UPDATE = "would_update"
    SKIPPED_MISSING_WORKSPACE = "skipped_missing_workspace"
    SKIPPED_MISSING_SKILL = "skipped_missing_skill"
    FAILED = "failed"


@dataclass(frozen=True)
class SkillSyncOptions:
    workspace_root: Path
    skill_pool_root: Path
    role: SyncRoleMode = "worker"
    dry_run: bool = False
    force: bool = False
    include_managers: bool = False
    include_builtin: bool = False
    skip_skill_pool: bool = False
    agent_ids: frozenset[str] = frozenset()
    manager_repository: JsonFileManagerRepository | None = None


@dataclass
class SkillSyncLineResult:
    agent_id: str
    role: SyncSkillKey
    outcome: SkillSyncOutcome
    dest: Path | None = None
    message: str = ""


@dataclass
class SkillSyncSummary:
    results: list[SkillSyncLineResult] = field(default_factory=list)

    def count(self, outcome: SkillSyncOutcome) -> int:
        return sum(1 for r in self.results if r.outcome == outcome)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def skill_source_path(role: ProtocolRole) -> Path:
    return common_skills_dir() / skill_dir_name(role) / "SKILL.md"


def skill_dest_path(workspace: Path, role: ProtocolRole) -> Path:
    return workspace / "skills" / skill_dir_name(role) / "SKILL.md"


def skill_pool_dest_path(role: ProtocolRole, pool_root: Path) -> Path:
    return pool_root / skill_dir_name(role) / "SKILL.md"


def mineru_skill_source_dir() -> Path:
    return copaw_skills_dir() / MINERU_SKILL_NAME


def worker_skill_source_dir() -> Path:
    return copaw_skills_dir() / WORKER_SKILL_NAME


def mineru_skill_dest_dir(workspace: Path) -> Path:
    return workspace / "skills" / MINERU_SKILL_NAME


def worker_skill_dest_dir(workspace: Path) -> Path:
    return workspace / "skills" / WORKER_SKILL_NAME


def mineru_skill_pool_dest(pool_root: Path) -> Path:
    return pool_root / MINERU_SKILL_NAME


def worker_skill_pool_dest(pool_root: Path) -> Path:
    return pool_root / WORKER_SKILL_NAME


def _should_skip_manifest_path(relative: Path) -> bool:
    if relative.name in _MANIFEST_SKIP_NAMES:
        return True
    if relative.suffix == ".pyc":
        return True
    return any(part == "__pycache__" for part in relative.parts)


def _directory_manifest_hash(directory: Path) -> str:
    digest = hashlib.sha256()
    if not directory.is_dir():
        return digest.hexdigest()
    for path in sorted(directory.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(directory)
        if _should_skip_manifest_path(relative):
            continue
        digest.update(str(relative).encode())
        digest.update(_sha256_file(path).encode())
    return digest.hexdigest()


def _skill_bundle_mounted(dest: Path) -> bool:
    return dest.is_dir() and (dest / "SKILL.md").is_file()


def sync_skill_bundle_dir(
    *,
    agent_id: str,
    role: SyncSkillKey,
    dest: Path,
    source_dir: Path,
    options: SkillSyncOptions,
    create_if_missing: bool = False,
) -> SkillSyncLineResult:
    if not source_dir.is_dir():
        return SkillSyncLineResult(
            agent_id=agent_id,
            role=role,
            outcome=SkillSyncOutcome.FAILED,
            dest=dest,
            message=f"template missing: {source_dir}",
        )

    mounted = _skill_bundle_mounted(dest)

    if not mounted:
        if create_if_missing:
            if options.dry_run:
                return SkillSyncLineResult(
                    agent_id=agent_id,
                    role=role,
                    outcome=SkillSyncOutcome.WOULD_UPDATE,
                    dest=dest,
                    message="would create new skill entry",
                )
            shutil.copytree(source_dir, dest)
            return SkillSyncLineResult(
                agent_id=agent_id,
                role=role,
                outcome=SkillSyncOutcome.UPDATED,
                dest=dest,
                message="created new skill entry",
            )
        return SkillSyncLineResult(
            agent_id=agent_id,
            role=role,
            outcome=SkillSyncOutcome.SKIPPED_MISSING_SKILL,
            dest=dest,
            message=f"skill not mounted: {dest}",
        )

    if not options.force and _directory_manifest_hash(source_dir) == _directory_manifest_hash(dest):
        return SkillSyncLineResult(
            agent_id=agent_id,
            role=role,
            outcome=SkillSyncOutcome.UNCHANGED,
            dest=dest,
        )

    if options.dry_run:
        return SkillSyncLineResult(
            agent_id=agent_id,
            role=role,
            outcome=SkillSyncOutcome.WOULD_UPDATE,
            dest=dest,
        )

    shutil.rmtree(dest)
    shutil.copytree(source_dir, dest)
    return SkillSyncLineResult(
        agent_id=agent_id,
        role=role,
        outcome=SkillSyncOutcome.UPDATED,
        dest=dest,
    )


_ALL_POOL_ROLES: list[ProtocolRole] = ["worker", "manager", "manager_converter"]


def roles_to_sync_pool(role_mode: SyncRoleMode) -> list[ProtocolRole]:
    if role_mode == "worker":
        return ["worker"]
    if role_mode == "manager":
        return ["manager"]
    if role_mode == "manager_converter":
        return ["manager_converter"]
    return list(_ALL_POOL_ROLES)


def sync_skill_file(
    *,
    agent_id: str,
    role: ProtocolRole,
    dest: Path,
    options: SkillSyncOptions,
    missing_skill_message: str | None = None,
    create_if_missing: bool = False,
) -> SkillSyncLineResult:
    src = skill_source_path(role)

    if not dest.is_file():
        if create_if_missing and src.is_file():
            if options.dry_run:
                return SkillSyncLineResult(
                    agent_id=agent_id,
                    role=role,
                    outcome=SkillSyncOutcome.WOULD_UPDATE,
                    dest=dest,
                    message="would create new skill entry",
                )
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
            return SkillSyncLineResult(
                agent_id=agent_id,
                role=role,
                outcome=SkillSyncOutcome.UPDATED,
                dest=dest,
                message="created new skill entry",
            )
        message = missing_skill_message or f"skill not mounted: {dest}"
        return SkillSyncLineResult(
            agent_id=agent_id,
            role=role,
            outcome=SkillSyncOutcome.SKIPPED_MISSING_SKILL,
            dest=dest,
            message=message,
        )

    if not src.is_file():
        return SkillSyncLineResult(
            agent_id=agent_id,
            role=role,
            outcome=SkillSyncOutcome.FAILED,
            dest=dest,
            message=f"template missing: {src}",
        )

    if not options.force and _sha256_file(src) == _sha256_file(dest):
        return SkillSyncLineResult(
            agent_id=agent_id,
            role=role,
            outcome=SkillSyncOutcome.UNCHANGED,
            dest=dest,
        )

    if options.dry_run:
        return SkillSyncLineResult(
            agent_id=agent_id,
            role=role,
            outcome=SkillSyncOutcome.WOULD_UPDATE,
            dest=dest,
        )

    shutil.copy2(src, dest)
    return SkillSyncLineResult(
        agent_id=agent_id,
        role=role,
        outcome=SkillSyncOutcome.UPDATED,
        dest=dest,
    )


def sync_one_skill(
    *,
    agent_id: str,
    role: ProtocolRole,
    workspace: Path,
    options: SkillSyncOptions,
) -> SkillSyncLineResult:
    if role == "worker":
        dest = worker_skill_dest_dir(workspace)
        if not workspace.is_dir():
            return SkillSyncLineResult(
                agent_id=agent_id,
                role=WORKER_SKILL_NAME,
                outcome=SkillSyncOutcome.SKIPPED_MISSING_WORKSPACE,
                dest=dest,
                message=f"workspace not found: {workspace}",
            )
        return sync_skill_bundle_dir(
            agent_id=agent_id,
            role=WORKER_SKILL_NAME,
            dest=dest,
            source_dir=worker_skill_source_dir(),
            options=options,
        )

    dest = skill_dest_path(workspace, role)

    if not workspace.is_dir():
        return SkillSyncLineResult(
            agent_id=agent_id,
            role=role,
            outcome=SkillSyncOutcome.SKIPPED_MISSING_WORKSPACE,
            dest=dest,
            message=f"workspace not found: {workspace}",
        )

    return sync_skill_file(
        agent_id=agent_id,
        role=role,
        dest=dest,
        options=options,
    )


def sync_skill_pool(role: ProtocolRole, options: SkillSyncOptions) -> SkillSyncLineResult:
    if role == "worker":
        return sync_skill_bundle_dir(
            agent_id=SKILL_POOL_AGENT_ID,
            role=WORKER_SKILL_NAME,
            dest=worker_skill_pool_dest(options.skill_pool_root),
            source_dir=worker_skill_source_dir(),
            options=options,
            create_if_missing=True,
        )
    dest = skill_pool_dest_path(role, options.skill_pool_root)
    return sync_skill_file(
        agent_id=SKILL_POOL_AGENT_ID,
        role=role,
        dest=dest,
        options=options,
        create_if_missing=True,
    )


def sync_skill_pool_for_roles(options: SkillSyncOptions) -> SkillSyncSummary:
    summary = SkillSyncSummary()
    if options.skip_skill_pool:
        return summary
    for role in roles_to_sync_pool(options.role):
        summary.results.append(sync_skill_pool(role, options))
    return summary


def _filter_by_agent_ids(items: list[CopawAgentListItem], agent_ids: frozenset[str]) -> list[CopawAgentListItem]:
    if not agent_ids:
        return items
    return [item for item in items if item.id in agent_ids]


def _roles_for_item(
    item: CopawAgentListItem,
    *,
    role_mode: SyncRoleMode,
    manager_ids: set[str],
    include_builtin: bool,
) -> list[ProtocolRole]:
    if role_mode == "worker":
        if item.id in manager_ids:
            return []
        if is_builtin_agent(item.id) and not include_builtin:
            return []
        return ["worker"]
    if role_mode == "manager":
        if item.id in manager_ids:
            return ["manager"]
        return []
    if role_mode == "manager_converter":
        if item.id in manager_ids:
            return ["manager_converter"]
        return []
    roles: list[ProtocolRole] = []
    if item.id in manager_ids:
        roles.extend(["manager", "manager_converter"])
    elif not is_builtin_agent(item.id) or include_builtin:
        roles.append("worker")
    return roles


def select_agents(
    items: list[CopawAgentListItem],
    options: SkillSyncOptions,
    manager_ids: set[str],
) -> list[CopawAgentListItem]:
    items = _filter_by_agent_ids(items, options.agent_ids)
    if options.role == "worker":
        return filter_worker_agents(
            items,
            manager_ids,
            include_managers=options.include_managers,
            include_builtin=options.include_builtin,
        )
    if options.role in ("manager", "manager_converter"):
        return filter_manager_agents(items, manager_ids)
    if options.include_builtin:
        return items
    return [item for item in items if not is_builtin_agent(item.id)]


def sync_skills_for_agents(
    items: list[CopawAgentListItem],
    options: SkillSyncOptions,
) -> SkillSyncSummary:
    repo = options.manager_repository or JsonFileManagerRepository()
    manager_ids = manager_qwenpaw_ids(manager_repository=repo)
    selected = select_agents(items, options, manager_ids)
    summary = SkillSyncSummary()

    for item in selected:
        workspace = resolve_workspace_dir(item, options.workspace_root)
        for role in _roles_for_item(
            item,
            role_mode=options.role,
            manager_ids=manager_ids,
            include_builtin=options.include_builtin,
        ):
            summary.results.append(
                sync_one_skill(
                    agent_id=item.id,
                    role=role,
                    workspace=workspace,
                    options=options,
                )
            )

    return summary


def sync_mineru_skill_dir(
    *,
    agent_id: str,
    dest: Path,
    options: SkillSyncOptions,
    create_if_missing: bool = False,
) -> SkillSyncLineResult:
    return sync_skill_bundle_dir(
        agent_id=agent_id,
        role=MINERU_SKILL_NAME,
        dest=dest,
        source_dir=mineru_skill_source_dir(),
        options=options,
        create_if_missing=create_if_missing,
    )


def sync_mineru_skill_pool(options: SkillSyncOptions) -> SkillSyncLineResult:
    dest = mineru_skill_pool_dest(options.skill_pool_root)
    return sync_mineru_skill_dir(
        agent_id=SKILL_POOL_AGENT_ID,
        dest=dest,
        options=options,
        create_if_missing=True,
    )


def select_agents_for_mineru(
    items: list[CopawAgentListItem],
    options: SkillSyncOptions,
) -> list[CopawAgentListItem]:
    items = _filter_by_agent_ids(items, options.agent_ids)
    if options.include_builtin:
        return items
    return [item for item in items if not is_builtin_agent(item.id)]


def sync_mineru_for_agents(
    items: list[CopawAgentListItem],
    options: SkillSyncOptions,
) -> SkillSyncSummary:
    selected = select_agents_for_mineru(items, options)
    summary = SkillSyncSummary()

    for item in selected:
        workspace = resolve_workspace_dir(item, options.workspace_root)
        dest = mineru_skill_dest_dir(workspace)

        if not workspace.is_dir():
            summary.results.append(
                SkillSyncLineResult(
                    agent_id=item.id,
                    role=MINERU_SKILL_NAME,
                    outcome=SkillSyncOutcome.SKIPPED_MISSING_WORKSPACE,
                    dest=dest,
                    message=f"workspace not found: {workspace}",
                )
            )
            continue

        summary.results.append(
            sync_mineru_skill_dir(
                agent_id=item.id,
                dest=dest,
                options=options,
            )
        )

    return summary


def sync_mineru_skills(
    items: list[CopawAgentListItem],
    options: SkillSyncOptions,
) -> SkillSyncSummary:
    summary = SkillSyncSummary()
    if not options.skip_skill_pool:
        summary.results.append(sync_mineru_skill_pool(options))
    summary.results.extend(sync_mineru_for_agents(items, options).results)
    return summary
