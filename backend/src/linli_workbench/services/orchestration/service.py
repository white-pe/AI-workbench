from __future__ import annotations

from linli_workbench.core.config import get_settings
from linli_workbench.integrations.agent_dispatch import AgentDispatch
from linli_workbench.persistence.memory_store import get_store
from linli_workbench.realtime.connection_manager import get_ws_manager
from linli_workbench.domain.workflow_validator import WorkflowSpecValidator
from linli_workbench.services.risk_monitor_service import RiskMonitorService
from linli_workbench.services.manager_converter_service import ManagerConverterService
from linli_workbench.services.workflow_projection_service import WorkflowProjectionService

from linli_workbench.services.orchestration.agent_runner import AgentRunnerMixin
from linli_workbench.services.orchestration.broadcast import BroadcastMixin
from linli_workbench.services.orchestration.graph_builder import GraphBuilderMixin
from linli_workbench.services.orchestration.human_guidance import HumanGuidanceMixin
from linli_workbench.services.orchestration.node_runner import NodeRunnerMixin
from linli_workbench.services.orchestration.planning import PlanningMixin
from linli_workbench.services.orchestration.prompts import PromptsMixin
from linli_workbench.services.orchestration.task_registry import TaskRegistryMixin
from linli_workbench.services.orchestration.workflow_runner import WorkflowRunnerMixin


class OrchestrationService(
    TaskRegistryMixin,
    HumanGuidanceMixin,
    PlanningMixin,
    WorkflowRunnerMixin,
    GraphBuilderMixin,
    NodeRunnerMixin,
    AgentRunnerMixin,
    PromptsMixin,
    BroadcastMixin,
):
    def __init__(self) -> None:
        self.store = get_store()
        self.settings = get_settings()
        self.dispatch = AgentDispatch()
        self.ws = get_ws_manager()
        self.validator = WorkflowSpecValidator()
        self.projection = WorkflowProjectionService()
        self.risk_monitor = RiskMonitorService()
        self.manager_converter = ManagerConverterService(self.dispatch, self.settings)
