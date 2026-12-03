from __future__ import annotations

from linli_workbench.domain.risk_monitoring import RiskMonitorMode
from linli_workbench.domain.state_machine import EventLifecycle, LIFECYCLE_LABELS, lifecycle_to_status
from linli_workbench.schemas.workbench import EventSummary


def build_event_summary(
    *,
    event_id: str,
    title: str,
    lifecycle: EventLifecycle,
    created_at: str,
    updated_at: str | None = None,
    acceptance_eligible: bool = False,
    created_by_user_id: int | None = None,
    has_pending_human_action: bool = False,
    folder_id: str | None = None,
    data_source_id: str | None = None,
    risk_monitor_mode: RiskMonitorMode = "strict",
    auto_proceed_enabled: bool = False,
) -> EventSummary:
    updated = updated_at or created_at
    status = lifecycle_to_status(lifecycle)
    return EventSummary(
        id=event_id,
        title=title,
        lifecycle=lifecycle.value,
        status=status,  # type: ignore[arg-type]
        statusLabel=LIFECYCLE_LABELS[lifecycle],
        createdAt=created_at,
        updatedAt=updated,
        acceptanceEligible=acceptance_eligible,
        createdByUserId=created_by_user_id,
        hasPendingHumanAction=has_pending_human_action,
        folderId=folder_id,
        dataSourceId=data_source_id,
        riskMonitorMode=risk_monitor_mode,
        autoProceedEnabled=auto_proceed_enabled,
    )


def legacy_summary_from_dict(data: dict) -> EventSummary:
    """Load EventSummary from JSON summary block (backward compat)."""
    lifecycle_raw = data.get("lifecycle")
    if lifecycle_raw:
        lifecycle = EventLifecycle(lifecycle_raw)
    elif data.get("status") == "completed":
        lifecycle = EventLifecycle.COMPLETED
    else:
        lifecycle = EventLifecycle.DRAFT
    return build_event_summary(
        event_id=data["id"],
        title=data["title"],
        lifecycle=lifecycle,
        created_at=data["createdAt"],
        updated_at=data.get("updatedAt"),
        acceptance_eligible=bool(data.get("acceptanceEligible")),
        created_by_user_id=data.get("createdByUserId"),
        has_pending_human_action=bool(data.get("hasPendingHumanAction", False)),
        folder_id=data.get("folderId"),
        data_source_id=data.get("dataSourceId"),
        risk_monitor_mode=data.get("riskMonitorMode") or "strict",
        auto_proceed_enabled=bool(data.get("autoProceedEnabled", False)),
    )
