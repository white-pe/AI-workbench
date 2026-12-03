from __future__ import annotations

from linli_workbench.domain.state_machine import EventLifecycle
from linli_workbench.domain.workflow_spec import WorkflowRunRecord
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.workbench import WorkflowRunView


def unresolved_pending_human_actions(record: EventRecord) -> list[dict]:
    return [action for action in record.pending_human_actions if not action.get("resolved")]


def last_workflow_run(record: EventRecord) -> WorkflowRunRecord | None:
    return record.workflow_runs[-1] if record.workflow_runs else None


def workflow_run_to_view(run: WorkflowRunRecord | None) -> WorkflowRunView | None:
    if run is None:
        return None
    return WorkflowRunView(
        runId=run.run_id,
        status=run.status,
        error=run.error,
        endedAt=run.ended_at,
        converterPipeline=bool(getattr(run, "converter_pipeline", False)),
    )


def compute_acceptance_eligible(record: EventRecord) -> bool:
    """Deprecated API compat: prefer lifecycle == awaiting_acceptance."""
    if record.lifecycle == EventLifecycle.AWAITING_ACCEPTANCE:
        return True
    if record.lifecycle != EventLifecycle.EXECUTING:
        return False
    if unresolved_pending_human_actions(record):
        return False
    run = last_workflow_run(record)
    return run is not None and run.status == "completed"


def is_post_execution_lifecycle(lifecycle: EventLifecycle) -> bool:
    return lifecycle in (EventLifecycle.EXECUTING, EventLifecycle.AWAITING_ACCEPTANCE)


def resolve_planning_error(record: EventRecord) -> str | None:
    if record.planning_error:
        return record.planning_error
    for log in reversed(record.audit_logs):
        if log.action == "workflow.draft_failed":
            reason = log.payload.get("reason")
            if isinstance(reason, str) and reason.strip():
                return reason
    return None
