from __future__ import annotations

from typing import Any

from linli_workbench.domain.message_routing import collect_user_task_context
from linli_workbench.domain.state_machine import LIFECYCLE_LABELS
from linli_workbench.domain.workflow_spec import AgentSessionRecord, WorkflowNode, node_has_business_data_access
from linli_workbench.persistence.records import EventRecord
from linli_workbench.services.manager_prompt_nl import prepare_manager_prompt_nl
from linli_workbench.services.protocol_prompt import (
    agent_catalog_entry_for_prompt,
    build_manager_prompt_context,
    build_worker_prompt_context,
    manager_prompt_stable_digest,
    prior_outputs_for_prompt,
    state_snapshot_for_prompt,
    worker_prompt_stable_digest,
)
from linli_workbench.services.worker_prompt_nl import prepare_worker_prompt_nl
from linli_workbench.services.orchestration.types import GraphState


class PromptsMixin:
    def _manager_prompt(
        self,
        record: EventRecord,
        event_id: str,
        user_text: str,
        manager,
        selected_agents: list,
        *,
        session: AgentSessionRecord | None = None,
        manager_memories: list[dict[str, Any]] | None = None,
    ) -> str:
        from linli_workbench.persistence.db.sync_bridge import run_async
        from linli_workbench.services.file_views import prepare_files_for_agent_prompt

        files = prepare_files_for_agent_prompt(event_id, record.files)
        candidates = [agent_catalog_entry_for_prompt(agent) for agent in selected_agents]
        state = self._prompt_state_snapshot(record)
        latest_text, user_messages = collect_user_task_context(record)
        task_text = latest_text or user_text
        draft_spec: dict | None = None
        draft_item = next(
            (item for item in reversed(record.workflow_specs) if item.status == "draft"),
            None,
        )
        if draft_item is not None:
            draft_spec = draft_item.spec.model_dump()
        elif record.workflow_spec is not None:
            draft_spec = record.workflow_spec.model_dump()
        from linli_workbench.services.session_users_prompt import session_users_for_prompt

        session_users = run_async(session_users_for_prompt(record))
        business_data: dict | None = None
        if record.data_source_id:
            try:
                from linli_workbench.services.business_data import BusinessDataService

                business_data = run_async(
                    BusinessDataService().load_manager_business_context(record)
                )
            except Exception:
                business_data = None
        full_context = build_manager_prompt_context(
            task_text=task_text,
            candidate_agents=candidates,
            files=files,
            state=state,
            user_messages=user_messages,
            draft_workflow_spec=draft_spec,
            session_users=session_users,
            business_data=business_data,
            manager_memories=manager_memories,
        )
        digest = manager_prompt_stable_digest(
            event_id=event_id,
            task_text=task_text,
            candidate_agents=candidates,
            files=files,
            session_users=session_users,
            data_source_id=record.data_source_id,
        )
        return prepare_manager_prompt_nl(
            full_context=full_context,
            session=session,
            stable_digest=digest,
            allow_delta=self.settings.agent_backend == "copaw",
        )

    def _prompt_state_snapshot(
        self,
        record: EventRecord,
        current_node_id: str | None = None,
        *,
        include_latest_resolution: bool = True,
    ) -> dict:
        latest_run = record.workflow_runs[-1] if record.workflow_runs else None
        latest_spec = record.workflow_specs[-1] if record.workflow_specs else None
        completed_node_ids = [
            step.nodeId
            for step in record.workflow
            if step.nodeId and step.state == "done" and step.nodeId != "manager"
        ]
        last_status = None
        for action in reversed(record.pending_human_actions):
            if isinstance(action, dict) and action.get("status"):
                last_status = action.get("status")
                break
        pending = self._unresolved_human_actions(record)
        if current_node_id is not None:
            pending = [item for item in pending if item.get("nodeId") == current_node_id]
        latest_resolution = None
        if include_latest_resolution:
            latest_resolution = self._latest_user_resolution(record, current_node_id)
        return state_snapshot_for_prompt(
            lifecycle=record.lifecycle,
            confirmed=record.confirmed,
            workflow_id=record.workflow_id,
            workflow_version=latest_spec.version if latest_spec else None,
            run_id=latest_run.run_id if latest_run else None,
            current_node_id=current_node_id or (latest_run.current_node_id if latest_run else None),
            completed_node_ids=completed_node_ids,
            pending_human_actions=pending,
            latest_user_resolution=latest_resolution,
            last_agent_result_status=last_status,
        )

    def _state_snapshot(self, record: EventRecord, current_node_id: str | None = None) -> dict:
        latest_run = record.workflow_runs[-1] if record.workflow_runs else None
        latest_spec = record.workflow_specs[-1] if record.workflow_specs else None
        completed_node_ids = [
            step.nodeId
            for step in record.workflow
            if step.nodeId and step.state == "done" and step.nodeId != "manager"
        ]
        last_status = None
        for action in reversed(record.pending_human_actions):
            if isinstance(action, dict) and action.get("status"):
                last_status = action.get("status")
                break
        return {
            "lifecycle": record.lifecycle.value,
            "lifecycleLabel": LIFECYCLE_LABELS[record.lifecycle],
            "confirmed": record.confirmed,
            "workflowId": record.workflow_id,
            "workflowVersion": latest_spec.version if latest_spec else None,
            "runId": latest_run.run_id if latest_run else None,
            "currentNodeId": current_node_id or (latest_run.current_node_id if latest_run else None),
            "completedNodeIds": completed_node_ids,
            "pendingHumanActions": self._unresolved_human_actions(record),
            "resolvedHumanActions": self._resolved_human_actions(record),
            "latestUserResolution": self._latest_user_resolution(record, current_node_id),
            "lastAgentResultStatus": last_status,
        }

    @staticmethod
    def _risk_file_summaries(record: EventRecord) -> list[dict[str, Any]]:
        return [
            {
                "id": item.id,
                "name": item.name,
                "source": item.source,
                "mimeType": item.mimeType,
                "description": item.description,
            }
            for item in record.files
        ]

    def _node_prompt(
        self,
        node: WorkflowNode,
        state: GraphState,
        record: EventRecord,
        *,
        session: AgentSessionRecord | None = None,
        business_schema: dict | None = None,
        agent_memories: list[dict[str, Any]] | None = None,
    ) -> str:
        from linli_workbench.persistence.db.sync_bridge import run_async
        from linli_workbench.services.file_views import prepare_files_for_agent_prompt
        from linli_workbench.services.session_users_prompt import session_users_for_prompt

        session_users = run_async(session_users_for_prompt(record))
        resolved_agent_memories: list[dict[str, Any]] = agent_memories or []
        if agent_memories is None and node.agent_id:
            try:
                from linli_workbench.services.agent_memory_service import AgentMemoryService

                resolved_agent_memories = run_async(
                    AgentMemoryService().memories_for_node(
                        agent_id=node.agent_id,
                        node=node,
                    )
                )
            except Exception:
                agent_memories = []
        user_guidance = self._node_user_guidance(record, node.id)
        queued_guidance = self._queued_user_guidance_for_node(record, node.id)
        files = prepare_files_for_agent_prompt(record.summary.id, record.files)
        mode = (
            record.workflow_spec.metadata.get("mode", "collaborative")
            if record.workflow_spec
            else "collaborative"
        )
        completed_node_ids = [
            step.nodeId
            for step in record.workflow
            if step.nodeId and step.state == "done" and step.nodeId != "manager"
        ]
        include_current_retry = node.id in state["outputs"] or any(
            isinstance(action, dict)
            and action.get("nodeId") == node.id
            and action.get("status") in {"NEED_HUMAN", "need_human"}
            for action in record.pending_human_actions
        )
        node_agent_by_id: dict[str, str] = {}
        node_title_by_id: dict[str, str] = {}
        if record.workflow_spec is not None:
            for spec_node in record.workflow_spec.nodes:
                if spec_node.kind != "control" and spec_node.agent_id:
                    node_agent_by_id[spec_node.id] = spec_node.agent_id
                if spec_node.id:
                    node_title_by_id[spec_node.id] = spec_node.title or ""
        omit_same_agent_upstream = bool(
            self.settings.agent_backend == "copaw"
            and session is not None
            and session.last_context_stable_digest
        )
        prior_outputs = prior_outputs_for_prompt(
            state["outputs"],
            completed_node_ids=completed_node_ids,
            current_node_id=node.id,
            include_current_retry=include_current_retry,
            current_agent_id=node.agent_id,
            node_agent_by_id=node_agent_by_id,
            omit_same_agent_upstream=omit_same_agent_upstream,
            node_title_by_id=node_title_by_id,
        )
        prompt_state = self._prompt_state_snapshot(
            record,
            node.id,
            include_latest_resolution=not user_guidance,
        )
        full_context = build_worker_prompt_context(
            node_id=node.id,
            node_title=node.title,
            node_description=node.description,
            files=files,
            state=prompt_state,
            prior_outputs=prior_outputs,
            user_guidance=user_guidance,
            queued_user_guidance=queued_guidance,
            mode=mode,
            business_schema=business_schema,
            session_users=session_users,
            agent_memories=resolved_agent_memories,
        )
        digest = worker_prompt_stable_digest(
            event_id=record.summary.id,
            files=files,
            mode=mode,
            session_users=session_users,
        )
        run = self._resolve_run(record, None)
        node_data_source_id = (
            record.data_source_id if node_has_business_data_access(node) else None
        )
        return prepare_worker_prompt_nl(
            full_context=full_context,
            session=session,
            node_id=node.id,
            stable_digest=digest,
            allow_delta=self.settings.agent_backend == "copaw",
            event_id=record.summary.id,
            data_source_id=node_data_source_id,
            run_id=run.run_id if run else None,
        )
