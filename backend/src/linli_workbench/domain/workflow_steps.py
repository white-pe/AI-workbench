from __future__ import annotations

from linli_workbench.schemas.workbench import WorkflowStep

PLACEHOLDER_WAIT_STEP_ID = "w0"
MANAGER_PREVIEW_STEP_ID = "w-mgr"


def normalize_workflow_steps(steps: list[WorkflowStep]) -> list[WorkflowStep]:
    """Drop draft placeholder ``w0`` once Manager preview step ``w-mgr`` exists."""
    if not steps:
        return steps
    if not any(step.id == MANAGER_PREVIEW_STEP_ID for step in steps):
        return steps
    return [step for step in steps if step.id != PLACEHOLDER_WAIT_STEP_ID]
