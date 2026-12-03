from typing import Literal

from fastapi import APIRouter, Query

from linli_workbench.schemas.dashboard import (
    DashboardCollaborationFilesSnapshot,
    DashboardDigitalWorkersSnapshot,
    DashboardHumanInLoopSnapshot,
    DashboardRiskComplianceSnapshot,
    DashboardOverviewSnapshot,
    DashboardSnapshot,
    DashboardWorkflowExecutionSnapshot,
)
from linli_workbench.services.dashboard_service import DashboardService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardSnapshot)
async def get_dashboard(
    status: Literal["all", "running", "online", "offline"] = "all",
    limit_workers: int = Query(default=7, alias="limitWorkers", ge=1, le=100),
    limit_risks: int = Query(default=4, alias="limitRisks", ge=1, le=100),
) -> DashboardSnapshot:
    return DashboardService().get_snapshot(
        status=status,
        limit_workers=limit_workers,
        limit_risks=limit_risks,
    )


@router.get("/overview", response_model=DashboardOverviewSnapshot)
async def get_dashboard_overview() -> DashboardOverviewSnapshot:
    return DashboardService().get_event_overview_snapshot()


@router.get("/workflow-execution", response_model=DashboardWorkflowExecutionSnapshot)
async def get_dashboard_workflow_execution() -> DashboardWorkflowExecutionSnapshot:
    return DashboardService().get_workflow_execution_snapshot()


@router.get("/digital-workers", response_model=DashboardDigitalWorkersSnapshot)
async def get_dashboard_digital_workers() -> DashboardDigitalWorkersSnapshot:
    return DashboardService().get_digital_workers_snapshot()


@router.get("/human-in-the-loop", response_model=DashboardHumanInLoopSnapshot)
async def get_dashboard_human_in_loop() -> DashboardHumanInLoopSnapshot:
    return DashboardService().get_human_in_loop_snapshot()


@router.get("/risk-compliance", response_model=DashboardRiskComplianceSnapshot)
async def get_dashboard_risk_compliance() -> DashboardRiskComplianceSnapshot:
    return DashboardService().get_risk_compliance_snapshot()


@router.get("/collaboration-files", response_model=DashboardCollaborationFilesSnapshot)
async def get_dashboard_collaboration_files() -> DashboardCollaborationFilesSnapshot:
    return DashboardService().get_collaboration_files_snapshot()


@router.get("/{event_id}", response_model=DashboardSnapshot)
async def get_dashboard_for_event(
    event_id: str,
    status: Literal["all", "running", "online", "offline"] = "all",
    limit_workers: int = Query(default=7, alias="limitWorkers", ge=1, le=100),
    limit_risks: int = Query(default=4, alias="limitRisks", ge=1, le=100),
) -> DashboardSnapshot:
    return DashboardService().get_snapshot(
        status=status,
        limit_workers=limit_workers,
        limit_risks=limit_risks,
        event_id=event_id,
    )
