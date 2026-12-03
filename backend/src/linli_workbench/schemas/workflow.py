from __future__ import annotations

from pydantic import BaseModel, Field

from linli_workbench.domain.workflow_spec import WorkflowSpec
from linli_workbench.domain.workflow_validator import WorkflowValidationResult
from linli_workbench.schemas.workbench import EventSummary, WorkflowStep


class WorkflowDraftCreate(BaseModel):
    spec: WorkflowSpec


class WorkflowDraftPatch(BaseModel):
    spec: WorkflowSpec


class WorkflowValidateRequest(BaseModel):
    event_id: str = Field(alias="eventId")
    spec: WorkflowSpec

    model_config = {"populate_by_name": True}


class WorkflowPreview(BaseModel):
    workflow_id: str = Field(alias="workflowId")
    version: int
    status: str
    validation: WorkflowValidationResult
    preview: list[WorkflowStep]
    spec: WorkflowSpec

    model_config = {"populate_by_name": True}


class WorkflowStartResponse(BaseModel):
    event: EventSummary
    workflow_id: str = Field(alias="workflowId")
    run_id: str = Field(alias="runId")

    model_config = {"populate_by_name": True}
