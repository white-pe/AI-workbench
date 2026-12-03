from fastapi import APIRouter

from linli_workbench.services.human_confirmation.schemas import (
    HumanConfirmationCreate,
    HumanConfirmationDelivery,
)
from linli_workbench.services.human_confirmation.service import HumanConfirmationService

router = APIRouter(prefix="/events", tags=["human-confirmations"])


@router.get(
    "/{event_id}/human-confirmations",
    response_model=list[HumanConfirmationDelivery],
    response_model_by_alias=True,
)
async def list_human_confirmations(event_id: str) -> list[HumanConfirmationDelivery]:
    return HumanConfirmationService().list_deliveries(event_id)


@router.post(
    "/{event_id}/human-confirmations",
    response_model=HumanConfirmationDelivery,
    response_model_by_alias=True,
    status_code=201,
)
async def send_human_confirmation(
    event_id: str,
    body: HumanConfirmationCreate,
) -> HumanConfirmationDelivery:
    return await HumanConfirmationService().send(event_id, body)
