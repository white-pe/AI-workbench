from __future__ import annotations

from dataclasses import dataclass, field

from linli_workbench.domain.risk_monitoring import RiskAssessmentRecord
from linli_workbench.domain.workflow_spec import AuditLogRecord
from linli_workbench.persistence.records import EventRecord


@dataclass
class RiskComplianceDashboardRecord:
    event_id: str
    title: str
    lifecycle: str
    risk_assessments: list[RiskAssessmentRecord] = field(default_factory=list)
    pending_human_actions: list[dict] = field(default_factory=list)
    audit_logs: list[AuditLogRecord] = field(default_factory=list)


def risk_compliance_dashboard_record_from_event(record: EventRecord) -> RiskComplianceDashboardRecord:
    return RiskComplianceDashboardRecord(
        event_id=record.summary.id,
        title=record.summary.title,
        lifecycle=record.lifecycle.value,
        risk_assessments=list(record.risk_assessments),
        pending_human_actions=list(record.pending_human_actions),
        audit_logs=list(record.audit_logs),
    )
