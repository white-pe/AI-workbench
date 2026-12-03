from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.mysql import DATETIME, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# 与 linli-cloud 等同库其它业务表区分；Alembic / ORM 均以此为准
TABLE_PREFIX = "workbench_"
ALEMBIC_VERSION_TABLE = f"{TABLE_PREFIX}alembic_version"

_DATETIME = DATETIME(fsp=3)
_SERVER_DEFAULT = text("CURRENT_TIMESTAMP(3)")
_ON_UPDATE = text("CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3)")


def _table(name: str) -> str:
    return f"{TABLE_PREFIX}{name}"


EVENTS_TABLE = _table("events")
EVENT_MEMBERS_TABLE = _table("event_members")
EVENT_PARTICIPANTS_TABLE = _table("event_participants")
EVENT_WORKFLOW_STEPS_TABLE = _table("event_workflow_steps")
EVENT_WORKFLOW_EDGES_TABLE = _table("event_workflow_edges")
EVENT_FILES_TABLE = _table("event_files")
EVENT_STAGED_FILES_TABLE = _table("event_staged_files")
MESSAGES_TABLE = _table("messages")
WORKFLOW_SPECS_TABLE = _table("workflow_specs")
WORKFLOW_RUNS_TABLE = _table("workflow_runs")
AGENT_SESSIONS_TABLE = _table("agent_sessions")
PENDING_HUMAN_ACTIONS_TABLE = _table("pending_human_actions")
AUDIT_LOGS_TABLE = _table("audit_logs")
USER_SETTINGS_TABLE = _table("user_settings")
NOTIFICATIONS_TABLE = _table("notifications")
EVENT_FOLDERS_TABLE = _table("event_folders")
EVENT_FOLDER_ITEMS_TABLE = _table("event_folder_items")
DATA_SOURCES_TABLE = _table("data_sources")
SCHEMA_RECORDS_TABLE = _table("schema_records")
BUSINESS_WRITE_LOG_TABLE = _table("business_write_log")
RISK_ASSESSMENTS_TABLE = _table("risk_assessments")
USER_CATALOG_ENTITLEMENTS_TABLE = _table("user_catalog_entitlements")
AGENT_MEMORIES_TABLE = _table("agent_memories")


class Base(DeclarativeBase):
    pass


class RowTimestampsMixin:
    created_at: Mapped[datetime] = mapped_column(
        _DATETIME,
        nullable=False,
        server_default=_SERVER_DEFAULT,
    )
    updated_at: Mapped[datetime] = mapped_column(
        _DATETIME,
        nullable=False,
        server_default=_ON_UPDATE,
    )


class EventRow(RowTimestampsMixin, Base):
    __tablename__ = EVENTS_TABLE
    __table_args__ = (
        Index(f"ix_{EVENTS_TABLE}_updated_at", "updated_at"),
        Index(f"ix_{EVENTS_TABLE}_guide_draft_lifecycle", "guide_draft", "lifecycle"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    lifecycle: Mapped[str] = mapped_column(String(32), nullable=False)
    confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    guide_draft: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    manager_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    risk_monitor_agent_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    risk_monitor_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="strict")
    auto_proceed_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    risk_assessments: Mapped[list[dict] | None] = mapped_column(JSON(none_as_null=True), nullable=True)
    workflow_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    execution_cancel_requested: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    created_by_user_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    data_source_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    members: Mapped[list[EventMemberRow]] = relationship(back_populates="event", cascade="all, delete-orphan")
    workflow_steps: Mapped[list[EventWorkflowStepRow]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )
    workflow_edges: Mapped[list[EventWorkflowEdgeRow]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )
    files: Mapped[list[EventFileRow]] = relationship(back_populates="event", cascade="all, delete-orphan")
    staged_files: Mapped[list[EventStagedFileRow]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )
    messages: Mapped[list[MessageRow]] = relationship(back_populates="event", cascade="all, delete-orphan")
    workflow_specs: Mapped[list[WorkflowSpecRow]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )
    workflow_runs: Mapped[list[WorkflowRunRow]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )
    agent_sessions: Mapped[list[AgentSessionRow]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )
    pending_human_actions: Mapped[list[PendingHumanActionRow]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )
    risk_assessment_rows: Mapped[list[RiskAssessmentRow]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )
    audit_logs: Mapped[list[AuditLogRow]] = relationship(back_populates="event", cascade="all, delete-orphan")
    event_participants: Mapped[list[EventParticipantRow]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )


class EventParticipantRow(RowTimestampsMixin, Base):
    __tablename__ = EVENT_PARTICIPANTS_TABLE
    __table_args__ = (
        Index(f"ix_{EVENT_PARTICIPANTS_TABLE}_user_id", "user_id"),
    )

    event_id: Mapped[str] = mapped_column(
        String(64), ForeignKey(f"{EVENTS_TABLE}.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    invited_at: Mapped[datetime] = mapped_column(_DATETIME, nullable=False, server_default=_SERVER_DEFAULT)

    event: Mapped[EventRow] = relationship(back_populates="event_participants")


class EventMemberRow(RowTimestampsMixin, Base):
    __tablename__ = EVENT_MEMBERS_TABLE
    __table_args__ = (
        UniqueConstraint("event_id", "member_role", "catalog_id", name=f"uq_{EVENT_MEMBERS_TABLE}"),
        Index(f"ix_{EVENT_MEMBERS_TABLE}_catalog", "catalog_id", "member_role"),
        Index(f"ix_{EVENT_MEMBERS_TABLE}_event_id", "event_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(
        String(64), ForeignKey(f"{EVENTS_TABLE}.id", ondelete="CASCADE"), nullable=False
    )
    member_role: Mapped[str] = mapped_column(String(16), nullable=False)
    catalog_id: Mapped[str] = mapped_column(String(64), nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    tag: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    online: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    event: Mapped[EventRow] = relationship(back_populates="members")


class EventWorkflowStepRow(RowTimestampsMixin, Base):
    __tablename__ = EVENT_WORKFLOW_STEPS_TABLE
    __table_args__ = (
        UniqueConstraint("event_id", "step_id", name=f"uq_{EVENT_WORKFLOW_STEPS_TABLE}"),
        Index(f"ix_{EVENT_WORKFLOW_STEPS_TABLE}_event_id", "event_id"),
        Index(f"ix_{EVENT_WORKFLOW_STEPS_TABLE}_agent_id", "agent_id"),
    )

    event_id: Mapped[str] = mapped_column(
        String(64), ForeignKey(f"{EVENTS_TABLE}.id", ondelete="CASCADE"), primary_key=True
    )
    step_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    time: Mapped[str] = mapped_column(String(32), nullable=False, default="—")
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    role: Mapped[str] = mapped_column(String(128), nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    node_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    agent_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status_label: Mapped[str | None] = mapped_column(String(64), nullable=True)
    started_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    completed_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    latest_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    message_id: Mapped[str | None] = mapped_column(String(128), nullable=True)

    event: Mapped[EventRow] = relationship(back_populates="workflow_steps")


class EventWorkflowEdgeRow(RowTimestampsMixin, Base):
    __tablename__ = EVENT_WORKFLOW_EDGES_TABLE
    __table_args__ = (
        UniqueConstraint(
            "event_id",
            "from_node_id",
            "to_node_id",
            "kind",
            name=f"uq_{EVENT_WORKFLOW_EDGES_TABLE}_edge",
        ),
        Index(f"ix_{EVENT_WORKFLOW_EDGES_TABLE}_event_id", "event_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(
        String(64), ForeignKey(f"{EVENTS_TABLE}.id", ondelete="CASCADE"), nullable=False
    )
    from_node_id: Mapped[str] = mapped_column(String(64), nullable=False)
    to_node_id: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="normal")
    condition: Mapped[str | None] = mapped_column(String(255), nullable=True)
    label: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    event: Mapped[EventRow] = relationship(back_populates="workflow_edges")


class EventFileRow(RowTimestampsMixin, Base):
    __tablename__ = EVENT_FILES_TABLE
    __table_args__ = (Index(f"ix_{EVENT_FILES_TABLE}_event_id", "event_id"),)

    event_id: Mapped[str] = mapped_column(
        String(64), ForeignKey(f"{EVENTS_TABLE}.id", ondelete="CASCADE"), primary_key=True
    )
    file_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    who: Mapped[str] = mapped_column(String(128), nullable=False)
    when: Mapped[str] = mapped_column(String(32), nullable=False)
    size: Mapped[str] = mapped_column(String(32), nullable=False)
    ext: Mapped[str] = mapped_column(String(8), nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    byte_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    object_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    artifact_ref: Mapped[str | None] = mapped_column(String(512), nullable=True)
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="upload")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    signed_download_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    signed_url_expires_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    oss_sync_state: Mapped[str | None] = mapped_column(String(16), nullable=True)

    event: Mapped[EventRow] = relationship(back_populates="files")


class EventStagedFileRow(RowTimestampsMixin, Base):
    __tablename__ = EVENT_STAGED_FILES_TABLE
    __table_args__ = (Index(f"ix_{EVENT_STAGED_FILES_TABLE}_event_id", "event_id"),)

    event_id: Mapped[str] = mapped_column(
        String(64), ForeignKey(f"{EVENTS_TABLE}.id", ondelete="CASCADE"), primary_key=True
    )
    file_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    who: Mapped[str] = mapped_column(String(128), nullable=False)
    when: Mapped[str] = mapped_column(String(32), nullable=False)
    size: Mapped[str] = mapped_column(String(32), nullable=False)
    ext: Mapped[str] = mapped_column(String(8), nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    byte_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    object_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    artifact_ref: Mapped[str | None] = mapped_column(String(512), nullable=True)
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="upload")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    signed_download_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    signed_url_expires_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    oss_sync_state: Mapped[str | None] = mapped_column(String(16), nullable=True)

    event: Mapped[EventRow] = relationship(back_populates="staged_files")


class MessageRow(RowTimestampsMixin, Base):
    __tablename__ = MESSAGES_TABLE
    __table_args__ = (Index(f"ix_{MESSAGES_TABLE}_event_sort", "event_id", "sort_index"),)

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    event_id: Mapped[str] = mapped_column(
        String(64), ForeignKey(f"{EVENTS_TABLE}.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    sort_index: Mapped[int] = mapped_column(Integer, nullable=False)
    message_at: Mapped[datetime] = mapped_column(_DATETIME, nullable=False)
    author: Mapped[str] = mapped_column(String(128), nullable=False)
    author_role: Mapped[str | None] = mapped_column(String(32), nullable=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)

    event: Mapped[EventRow] = relationship(back_populates="messages")


class WorkflowSpecRow(RowTimestampsMixin, Base):
    __tablename__ = WORKFLOW_SPECS_TABLE
    __table_args__ = (
        UniqueConstraint("workflow_id", "version", name=f"uq_{WORKFLOW_SPECS_TABLE}_version"),
        Index(f"ix_{WORKFLOW_SPECS_TABLE}_workflow_id", "workflow_id"),
        Index(f"ix_{WORKFLOW_SPECS_TABLE}_event_id", "event_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workflow_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event_id: Mapped[str] = mapped_column(
        String(64), ForeignKey(f"{EVENTS_TABLE}.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    parent_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    spec: Mapped[dict] = mapped_column(JSON, nullable=False)

    event: Mapped[EventRow] = relationship(back_populates="workflow_specs")


class WorkflowRunRow(RowTimestampsMixin, Base):
    __tablename__ = WORKFLOW_RUNS_TABLE
    __table_args__ = (Index(f"ix_{WORKFLOW_RUNS_TABLE}_event_id", "event_id"),)

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[str] = mapped_column(
        String(64), ForeignKey(f"{EVENTS_TABLE}.id", ondelete="CASCADE"), nullable=False
    )
    workflow_id: Mapped[str] = mapped_column(String(64), nullable=False)
    thread_id: Mapped[str] = mapped_column(String(128), nullable=False)
    spec_version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    current_node_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    paused_node_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    outputs: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    node_results: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    node_user_guidance: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    queued_user_guidance: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    resume_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    ended_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    event: Mapped[EventRow] = relationship(back_populates="workflow_runs")


class AgentSessionRow(RowTimestampsMixin, Base):
    __tablename__ = AGENT_SESSIONS_TABLE
    __table_args__ = (UniqueConstraint("event_id", "agent_id", name=f"uq_{AGENT_SESSIONS_TABLE}"),)

    event_id: Mapped[str] = mapped_column(
        String(64), ForeignKey(f"{EVENTS_TABLE}.id", ondelete="CASCADE"), primary_key=True
    )
    agent_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    session_id: Mapped[str] = mapped_column(String(128), nullable=False)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False)
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    last_context_stable_digest: Mapped[str | None] = mapped_column(String(128), nullable=True)
    last_context_node_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    event: Mapped[EventRow] = relationship(back_populates="agent_sessions")


class PendingHumanActionRow(RowTimestampsMixin, Base):
    __tablename__ = PENDING_HUMAN_ACTIONS_TABLE
    __table_args__ = (Index(f"ix_{PENDING_HUMAN_ACTIONS_TABLE}_event_id", "event_id"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[str] = mapped_column(
        String(64), ForeignKey(f"{EVENTS_TABLE}.id", ondelete="CASCADE"), nullable=False
    )
    node_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    agent_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    action_type: Mapped[str] = mapped_column(String(32), nullable=False, default="confirm")
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="agent_result")
    resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    resolution_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    action_created_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    questions_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    handoff_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    available_actions_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    resolution_files_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    event: Mapped[EventRow] = relationship(back_populates="pending_human_actions")


class RiskAssessmentRow(RowTimestampsMixin, Base):
    __tablename__ = RISK_ASSESSMENTS_TABLE
    __table_args__ = (
        Index(f"ix_{RISK_ASSESSMENTS_TABLE}_event_sort", "event_id", "sort_order"),
        Index(f"ix_{RISK_ASSESSMENTS_TABLE}_level", "overall_risk_level"),
        Index(f"ix_{RISK_ASSESSMENTS_TABLE}_stage", "stage"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[str] = mapped_column(
        String(64), ForeignKey(f"{EVENTS_TABLE}.id", ondelete="CASCADE"), nullable=False
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stage: Mapped[str] = mapped_column(String(32), nullable=False)
    monitor_agent_id: Mapped[str] = mapped_column(String(64), nullable=False)
    monitor_agent: Mapped[str] = mapped_column(String(64), nullable=False, default="risk_monitor")
    overall_risk_level: Mapped[str] = mapped_column(String(16), nullable=False)
    should_block: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    target: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    findings: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    required_human_actions: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    checked_scopes: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    assessed_at: Mapped[str] = mapped_column(String(32), nullable=False)

    event: Mapped[EventRow] = relationship(back_populates="risk_assessment_rows")


class AuditLogRow(RowTimestampsMixin, Base):
    __tablename__ = AUDIT_LOGS_TABLE
    __table_args__ = (Index(f"ix_{AUDIT_LOGS_TABLE}_event_id", "event_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(
        String(64), ForeignKey(f"{EVENTS_TABLE}.id", ondelete="CASCADE"), nullable=False
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    at: Mapped[str] = mapped_column(String(32), nullable=False)
    actor: Mapped[str] = mapped_column(String(32), nullable=False, default="system")
    run_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    workflow_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    node_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    message_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    error_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    event: Mapped[EventRow] = relationship(back_populates="audit_logs")


class UserSettingsRow(RowTimestampsMixin, Base):
    __tablename__ = USER_SETTINGS_TABLE
    __table_args__ = (Index(f"ix_{USER_SETTINGS_TABLE}_user_id", "user_id"),)

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    notify_email_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notify_collab_email_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notify_web_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class NotificationRow(RowTimestampsMixin, Base):
    __tablename__ = NOTIFICATIONS_TABLE
    __table_args__ = (
        Index(f"ix_{NOTIFICATIONS_TABLE}_user_read", "user_id", "read_at"),
        UniqueConstraint("event_id", "pending_action_id", "user_id", "kind", name=f"uq_{NOTIFICATIONS_TABLE}_idem"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    event_id: Mapped[str] = mapped_column(
        String(64), ForeignKey(f"{EVENTS_TABLE}.id", ondelete="CASCADE"), nullable=False
    )
    pending_action_id: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False, default="human_action_required")
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    email_status: Mapped[str] = mapped_column(String(16), nullable=False, default="skipped")
    read_at: Mapped[datetime | None] = mapped_column(_DATETIME, nullable=True)


class DataSourceRow(RowTimestampsMixin, Base):
    __tablename__ = DATA_SOURCES_TABLE
    __table_args__ = (Index(f"ix_{DATA_SOURCES_TABLE}_owner", "created_by_user_id"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="managed")
    schema_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    table_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_by_user_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    connection_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="shared")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")


class SchemaRecordRow(RowTimestampsMixin, Base):
    __tablename__ = SCHEMA_RECORDS_TABLE
    __table_args__ = (
        UniqueConstraint(
            "data_source_id",
            "table_key",
            "row_key",
            name=f"uq_{SCHEMA_RECORDS_TABLE}_scope",
        ),
        Index(
            f"ix_{SCHEMA_RECORDS_TABLE}_source_table",
            "data_source_id",
            "table_key",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    data_source_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(f"{DATA_SOURCES_TABLE}.id", ondelete="CASCADE"),
        nullable=False,
    )
    table_key: Mapped[str] = mapped_column(String(64), nullable=False)
    row_key: Mapped[str] = mapped_column(String(255), nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class BusinessWriteLogRow(RowTimestampsMixin, Base):
    __tablename__ = BUSINESS_WRITE_LOG_TABLE
    __table_args__ = (
        UniqueConstraint(
            "event_id",
            "idempotency_key",
            name=f"uq_{BUSINESS_WRITE_LOG_TABLE}_idempotency",
        ),
        Index(f"ix_{BUSINESS_WRITE_LOG_TABLE}_event", "event_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    node_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    run_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    data_source_id: Mapped[str] = mapped_column(String(64), nullable=False)
    operation: Mapped[str] = mapped_column(String(128), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    result_refs: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class AgentMemoryRow(RowTimestampsMixin, Base):
    __tablename__ = AGENT_MEMORIES_TABLE
    __table_args__ = (
        UniqueConstraint("agent_id", "task_signature", name=f"uq_{AGENT_MEMORIES_TABLE}_agent_signature"),
        Index(f"ix_{AGENT_MEMORIES_TABLE}_agent_status", "agent_id", "status"),
        Index(f"ix_{AGENT_MEMORIES_TABLE}_updated", "updated_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    agent_id: Mapped[str] = mapped_column(String(64), nullable=False)
    agent_name: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    task_signature: Mapped[str] = mapped_column(String(64), nullable=False)
    task_text: Mapped[str] = mapped_column(Text, nullable=False)
    memory_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    usage_hint: Mapped[str] = mapped_column(Text, nullable=False, default="")
    success_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    last_event_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_node_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    payload: Mapped[dict | None] = mapped_column(JSON(none_as_null=True), nullable=True)


class EventFolderRow(RowTimestampsMixin, Base):
    __tablename__ = EVENT_FOLDERS_TABLE
    __table_args__ = (Index(f"ix_{EVENT_FOLDERS_TABLE}_user_sort", "user_id", "sort_order"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    items: Mapped[list[EventFolderItemRow]] = relationship(
        back_populates="folder", cascade="all, delete-orphan"
    )


class EventFolderItemRow(Base):
    __tablename__ = EVENT_FOLDER_ITEMS_TABLE
    __table_args__ = (
        Index(f"ix_{EVENT_FOLDER_ITEMS_TABLE}_folder", "folder_id"),
        Index(f"ix_{EVENT_FOLDER_ITEMS_TABLE}_user_event", "user_id", "event_id", unique=True),
    )

    event_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(f"{EVENTS_TABLE}.id", ondelete="CASCADE"),
        primary_key=True,
    )
    folder_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(f"{EVENT_FOLDERS_TABLE}.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)

    folder: Mapped[EventFolderRow] = relationship(back_populates="items")


class UserCatalogEntitlementRow(RowTimestampsMixin, Base):
    __tablename__ = USER_CATALOG_ENTITLEMENTS_TABLE

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    agent_ids: Mapped[list | None] = mapped_column(JSON, nullable=True)
    manager_ids: Mapped[list | None] = mapped_column(JSON, nullable=True)


class SysUserRow(Base):
    __tablename__ = "sys_user"

    user_id: Mapped[int | None] = mapped_column("user_id", BigInteger, primary_key=True, nullable=True)
    tenant_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    dept_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    user_name: Mapped[str | None] = mapped_column(String(30), nullable=True)
    nick_name: Mapped[str | None] = mapped_column(String(30), nullable=True)
    user_type: Mapped[str | None] = mapped_column(String(10), nullable=True)
    email: Mapped[str | None] = mapped_column(String(50), nullable=True)
    phonenumber: Mapped[str | None] = mapped_column(String(11), nullable=True)
    sex: Mapped[str | None] = mapped_column(String(1), nullable=True)
    avatar: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    password: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str | None] = mapped_column(String(1), nullable=True)
    del_flag: Mapped[str | None] = mapped_column(String(1), nullable=True)
    login_ip: Mapped[str | None] = mapped_column(String(128), nullable=True)
    login_date: Mapped[datetime | None] = mapped_column(_DATETIME, nullable=True)
    create_dept: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    create_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    create_time: Mapped[datetime | None] = mapped_column(_DATETIME, nullable=True)
    update_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    update_time: Mapped[datetime | None] = mapped_column(_DATETIME, nullable=True)
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True)
