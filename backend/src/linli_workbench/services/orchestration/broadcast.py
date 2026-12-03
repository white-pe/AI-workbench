from __future__ import annotations

from linli_workbench.domain.workflow_steps import normalize_workflow_steps
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.serialization import api_dict


class BroadcastMixin:
    async def _push_all(self, record: EventRecord) -> None:
        eid = record.summary.id
        record.workflow = normalize_workflow_steps(record.workflow)
        await self.ws.broadcast(eid, "event.updated", api_dict(self.store._to_summary(record)))
        if record.messages:
            await self.ws.broadcast(eid, "message.created", record.messages[-1].model_dump())
        await self.ws.broadcast(eid, "workflow.updated", [s.model_dump() for s in record.workflow])

