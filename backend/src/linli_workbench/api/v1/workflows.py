from fastapi import APIRouter

from linli_workbench.schemas.workflow import (
    WorkflowDraftCreate,
    WorkflowDraftPatch,
    WorkflowPreview,
    WorkflowStartResponse,
    WorkflowValidateRequest,
)
from linli_workbench.domain.workflow_validator import WorkflowValidationResult
from linli_workbench.services.workflow_service import WorkflowService

router = APIRouter(tags=["workflows"])


@router.post("/events/{event_id}/workflows/draft", response_model=WorkflowPreview, response_model_by_alias=True)
async def create_workflow_draft(event_id: str, body: WorkflowDraftCreate) -> WorkflowPreview:
    return await WorkflowService().create_draft(event_id, body.spec)


@router.patch("/workflows/{workflow_id}/draft", response_model=WorkflowPreview, response_model_by_alias=True)
async def update_workflow_draft(workflow_id: str, body: WorkflowDraftPatch) -> WorkflowPreview:
    return await WorkflowService().update_draft(workflow_id, body.spec)


@router.post("/workflows/validate", response_model=WorkflowValidationResult)
async def validate_workflow(body: WorkflowValidateRequest) -> WorkflowValidationResult:
    return WorkflowService().validate_for_event(body.event_id, body.spec)


@router.get("/workflows/{workflow_id}/preview", response_model=WorkflowPreview, response_model_by_alias=True)
async def get_workflow_preview(workflow_id: str) -> WorkflowPreview:
    return WorkflowService().get_preview(workflow_id)


@router.post("/workflows/{workflow_id}/start", response_model=WorkflowStartResponse, response_model_by_alias=True)
async def start_workflow(workflow_id: str) -> WorkflowStartResponse:
    return await WorkflowService().start_workflow(workflow_id)
