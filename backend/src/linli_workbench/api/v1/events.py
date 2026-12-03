from fastapi import APIRouter, Query

from linli_workbench.core.exceptions import AppError
from linli_workbench.core.request_context import get_current_user_id
from linli_workbench.schemas.event_folder import EventFolderAssignment
from linli_workbench.schemas.workbench import (
    CancelExecutionResponse,
    EventCreate,
    EventDetail,
    EventDetailCore,
    EventGuideSubmit,
    EventGuideSubmitResponse,
    EventPatch,
    EventSummary,
    EventWorkflowFragment,
    Message,
    NodeBusinessWriteRequest,
    NodeBusinessWriteResponse,
    NodeBusinessReadRequest,
    NodeBusinessReadResponse,
    UserMessageResponse,
)
from linli_workbench.services.event_access import require_visible_core_async
from linli_workbench.services.event_folder_service import EventFolderService
from linli_workbench.services.event_service import EventService
from linli_workbench.services.message_service import MessageService
from linli_workbench.services.orchestration_service import OrchestrationService
from linli_workbench.services.workflow_business_service import WorkflowBusinessService
from linli_workbench.services.workflow_service import WorkflowService
from linli_workbench.schemas.workbench import (
    HumanActionResolveRequest,
    HumanActionResolveResponse,
    UserMessageCreate,
)

router = APIRouter(prefix="/events", tags=["events"])
agent_business_router = APIRouter(prefix="/events", tags=["events"])


@router.get("", response_model=list[EventSummary], response_model_by_alias=True)
async def list_events() -> list[EventSummary]:
    return EventService().list_events()


@router.post("", response_model=EventSummary, status_code=201, response_model_by_alias=True)
async def create_event(body: EventCreate | None = None) -> EventSummary:
    payload = body or EventCreate()
    return await EventService().create_event(
        title=payload.title,
        manager_id=payload.manager_id,
        agent_ids=payload.agent_ids,
        guide_draft=payload.guide_draft,
        data_source_id=payload.data_source_id,
        risk_monitor_mode=payload.risk_monitor_mode,
        auto_proceed_enabled=payload.auto_proceed_enabled,
    )


@agent_business_router.post(
    "/writes",
    response_model=NodeBusinessWriteResponse,
    response_model_by_alias=True,
)
async def post_node_business_write(body: NodeBusinessWriteRequest) -> NodeBusinessWriteResponse:
    result = await WorkflowBusinessService().commit_node_business_write(
        body.event_id,
        body.node_id,
        operation=body.operation,
        data_source_id=body.data_source_id,
        idempotency_key=body.idempotency_key,
        payload=body.payload,
    )
    return NodeBusinessWriteResponse.model_validate(result)


@agent_business_router.post(
    "/reads",
    response_model=NodeBusinessReadResponse,
    response_model_by_alias=True,
)
async def post_node_business_read(body: NodeBusinessReadRequest) -> NodeBusinessReadResponse:
    result = await WorkflowBusinessService().query_node_business_read(
        body.event_id,
        body.node_id,
        data_source_id=body.data_source_id,
        ref=body.ref,
        limit=body.limit,
        offset=body.offset,
    )
    return NodeBusinessReadResponse.model_validate(result)


@router.post("/{event_id}/submit-guide", response_model=EventGuideSubmitResponse)
async def submit_guide(event_id: str, body: EventGuideSubmit) -> EventGuideSubmitResponse:
    return await EventService().submit_guide(
        event_id,
        title=body.title,
        manager_id=body.manager_id,
        agent_ids=body.agent_ids,
        text=body.text,
        data_source_id=body.data_source_id,
        data_source_id_set="data_source_id" in body.model_fields_set,
        participant_user_ids=body.participant_user_ids,
        risk_monitor_mode=body.risk_monitor_mode,
        auto_proceed_enabled=body.auto_proceed_enabled,
    )


@router.get("/{event_id}", response_model_by_alias=True)
async def get_event(
    event_id: str,
    legacy: bool = Query(False, description="Return full EventDetail including messages/workflow/files"),
) -> EventDetailCore | EventDetail:
    service = EventService()
    if legacy:
        return await service.get_detail_legacy(event_id)
    return await service.get_detail_core(event_id)


@router.get("/{event_id}/messages", response_model=list[Message], response_model_by_alias=True)
async def get_event_messages(event_id: str) -> list[Message]:
    return await EventService().get_messages(event_id)


@router.get(
    "/{event_id}/workflow",
    response_model=EventWorkflowFragment,
    response_model_by_alias=True,
)
async def get_event_workflow(event_id: str) -> EventWorkflowFragment:
    return await EventService().get_workflow(event_id)


@router.patch("/{event_id}", response_model=EventSummary, response_model_by_alias=True)
async def patch_event(event_id: str, body: EventPatch) -> EventSummary:
    if body.title is None and "data_source_id" not in body.model_fields_set:
        raise AppError("请提供 title 或 dataSourceId", status_code=422)
    return await EventService().patch_event(event_id, body)


@router.put("/{event_id}/folder", status_code=204)
async def put_event_folder(event_id: str, body: EventFolderAssignment) -> None:
    user_id = get_current_user_id()
    if user_id is None:
        raise AppError("缺少用户身份，请传 X-Linli-User-Id（数值）", status_code=401)
    await EventFolderService().assign_event_folder(user_id, event_id, folder_id=body.folder_id)


@router.delete("/{event_id}", status_code=204)
async def delete_event(event_id: str) -> None:
    EventService().delete_event(event_id)


@router.post("/{event_id}/messages")
async def post_message(event_id: str, body: UserMessageCreate) -> UserMessageResponse:
    return await MessageService().send_user_message(
        event_id,
        body.text,
        mentions=body.mentions,
        file_ids=body.file_ids,
    )


@router.post(
    "/{event_id}/human-actions/{action_id}/resolve",
    response_model=HumanActionResolveResponse,
    response_model_by_alias=True,
)
async def resolve_human_action(
    event_id: str,
    action_id: str,
    body: HumanActionResolveRequest,
) -> HumanActionResolveResponse:
    await require_visible_core_async(event_id)
    return await OrchestrationService().resolve_pending_human_action(
        event_id,
        action_id,
        body,
    )


@router.post("/{event_id}/confirm-planning", response_model=EventSummary, response_model_by_alias=True)
async def confirm_planning(event_id: str) -> EventSummary:
    return await WorkflowService().confirm_planning(event_id)


@router.post("/{event_id}/accept", response_model=EventSummary, response_model_by_alias=True)
async def accept_event(event_id: str) -> EventSummary:
    return await EventService().accept(event_id)


@router.post("/{event_id}/cancel-execution", response_model=CancelExecutionResponse)
async def cancel_execution(event_id: str) -> CancelExecutionResponse:
    await require_visible_core_async(event_id)
    return await OrchestrationService().cancel_execution(event_id)
