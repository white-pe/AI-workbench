from __future__ import annotations

from html import escape
import logging
from typing import Literal
from uuid import uuid4

from linli_workbench.core.config import get_settings
from linli_workbench.core.exceptions import AgentInvocationError, ConflictError
from linli_workbench.domain.workflow_spec import AuditLogRecord
from linli_workbench.persistence.memory_store import get_store, now_datetime
from linli_workbench.persistence.records import EventRecord
from linli_workbench.services.event_access import require_visible_async
from linli_workbench.services.file_service import get_file_service
from linli_workbench.services.human_confirmation.mailer import (
    ConfirmationMail,
    MailAttachment,
    SmtpMailer,
)
from linli_workbench.services.human_confirmation.repository import HumanConfirmationRepository
from linli_workbench.services.human_confirmation.schemas import (
    HumanConfirmationCreate,
    HumanConfirmationDelivery,
)
from linli_workbench.services.notification.service import NotificationRecipient, NotificationService

logger = logging.getLogger(__name__)


class HumanConfirmationService:
    """Send completed digital-worker outputs to a named human reviewer."""

    def __init__(self, mailer: SmtpMailer | None = None) -> None:
        self.settings = get_settings()
        self.store = get_store()
        self.repository = HumanConfirmationRepository(self.settings.human_confirmations_dir)
        self.files = get_file_service()
        self.mailer = mailer or SmtpMailer(self.settings)

    def list_deliveries(self, event_id: str) -> list[HumanConfirmationDelivery]:
        from linli_workbench.persistence.db.sync_bridge import run_async

        run_async(require_visible_async(event_id, store=self.store))
        return self.repository.list_for_event(event_id)

    async def send(
        self,
        event_id: str,
        request: HumanConfirmationCreate,
        *,
        trigger: Literal["manual", "automatic"] = "manual",
        workflow_run_id: str | None = None,
        source_node_id: str | None = None,
    ) -> HumanConfirmationDelivery:
        record = await require_visible_async(event_id, store=self.store)
        if trigger == "automatic":
            prior = self._existing_automatic_delivery(event_id, workflow_run_id)
            if prior is not None:
                return prior
        completed_steps = [
            step
            for step in record.workflow
            if step.state == "done" and step.nodeId != "manager" and step.latestOutput
        ]
        if not completed_steps:
            raise ConflictError("尚无已完成的数字员工方案，不能发送最终确认邮件")

        attachment_names: list[str] = []
        skipped_names: list[str] = []
        attachments: list[MailAttachment] = []
        if request.attach_files:
            attachments, skipped_names = await self._attachments(event_id)
            attachment_names = [item.filename for item in attachments]

        subject = request.subject or f"[待确认] {record.summary.title}"
        deep_link = self.settings.workbench_event_url(event_id)
        mail = ConfirmationMail(
            recipient_email=request.recipient_email,
            recipient_name=request.recipient_name,
            subject=subject,
            body=self._body(record, event_id, request, completed_steps, skipped_names, deep_link),
            html_body=self._html_body(record, event_id, request, completed_steps, skipped_names, deep_link),
            attachments=attachments,
        )
        delivery = HumanConfirmationDelivery(
            id=f"hc-{uuid4().hex[:12]}",
            eventId=event_id,
            recipientEmail=request.recipient_email,
            recipientName=request.recipient_name,
            subject=subject,
            status="sent",
            trigger=trigger,
            workflowRunId=workflow_run_id,
            sourceNodeId=source_node_id,
            requestedAt=now_datetime(),
            attachmentNames=attachment_names,
            skippedAttachmentNames=skipped_names,
        )
        try:
            await self.mailer.send(mail)
            delivery.sent_at = now_datetime()
        except ConflictError:
            raise
        except Exception as exc:
            logger.exception("human confirmation email failed: %s", exc)
            delivery.status = "failed"
            delivery.error = str(exc)
            self.repository.save(delivery)
            await self._audit_async(record, delivery)
            raise AgentInvocationError("最终确认邮件发送失败，请检查 SMTP 配置或稍后重试") from exc

        self.repository.save(delivery)
        await self._audit_async(record, delivery)
        return delivery

    async def send_automatically(
        self,
        event_id: str,
        *,
        workflow_run_id: str | None = None,
    ) -> HumanConfirmationDelivery | None:
        record = self.store.require(event_id)
        prior = self._existing_automatic_delivery(event_id, workflow_run_id)
        if prior is not None:
            return prior
        notification = NotificationService()
        recipient = await notification.lookup_user_recipient(record.created_by_user_id)
        if recipient is None or recipient.email is None:
            await self._audit_auto_skipped_once_async(
                record, workflow_run_id, "recipient_not_found"
            )
            return None
        if not self.settings.smtp_enabled:
            await self._audit_auto_skipped_once_async(
                record, workflow_run_id, "smtp_not_configured"
            )
            return None
        if not await notification.human_email_enabled(recipient):
            await self._audit_auto_skipped_once_async(
                record, workflow_run_id, "email_disabled"
            )
            return None
        request = self._request_from_user_recipient(recipient)
        try:
            return await self.send(
                event_id,
                request,
                trigger="automatic",
                workflow_run_id=workflow_run_id,
                source_node_id=None,
            )
        except (AgentInvocationError, ConflictError):
            return None

    @staticmethod
    def _request_from_user_recipient(recipient: NotificationRecipient) -> HumanConfirmationCreate:
        if recipient.email is None:
            raise ValueError("recipient email is required")
        return HumanConfirmationCreate(
            recipientEmail=recipient.email,
            recipientName=recipient.name or "验收负责人",
        )

    def _existing_automatic_delivery(
        self,
        event_id: str,
        workflow_run_id: str | None,
    ) -> HumanConfirmationDelivery | None:
        return next(
            (
                item
                for item in self.repository.list_for_event(event_id)
                if item.trigger == "automatic" and item.workflow_run_id == workflow_run_id
            ),
            None,
        )

    async def _audit_auto_skipped_once_async(
        self,
        record: EventRecord,
        workflow_run_id: str | None,
        reason: str,
        source_node_id: str | None = None,
    ) -> None:
        if any(
            item.action == "human_confirmation.email_skipped"
            and item.payload.get("workflow_run_id") == workflow_run_id
            and item.payload.get("reason") == reason
            for item in record.audit_logs
        ):
            return
        await self.store.append_audit_entry_async(
            record.summary.id,
            record,
            AuditLogRecord(
                action="human_confirmation.email_skipped",
                at=now_datetime(),
                payload={
                    "workflow_run_id": workflow_run_id,
                    "source_node_id": source_node_id,
                    "reason": reason,
                },
            ),
        )

    async def _attachments(self, event_id: str) -> tuple[list[MailAttachment], list[str]]:
        record = self.store.require(event_id)
        selected: list[MailAttachment] = []
        skipped: list[str] = []
        total_bytes = 0
        for item in record.files:
            try:
                _, content = await self.files.resolve_file_bytes(event_id, item.id)
            except Exception:
                skipped.append(item.name)
                continue
            if total_bytes + len(content) > self.settings.human_confirmation_max_attachment_bytes:
                skipped.append(item.name)
                continue
            selected.append(
                MailAttachment(
                    filename=item.name,
                    content=content,
                    mime_type=item.mimeType or "application/octet-stream",
                )
            )
            total_bytes += len(content)
        return selected, skipped

    @staticmethod
    def _body(record, event_id: str, request, completed_steps, skipped_names: list[str], deep_link: str) -> str:
        lines = [
            f"{request.recipient_name}，您好：",
            "",
            (
                "数字员工已完成本次任务执行，当前流程已进入待验收状态。"
                "请您审核以下交付内容，并在工作台中完成验收确认或反馈修改意见。"
            ),
            "",
            "一、验收事项",
            "事项标题：最终验收确认",
            f"所属任务：{record.summary.title}",
            f"任务编号：{record.summary.id}",
            "当前状态：待验收",
            "",
            "二、交付摘要",
        ]
        for index, step in enumerate(completed_steps, start=1):
            lines.extend(
                [
                    f"{index}. {step.title}（{step.role}）",
                    f"   {step.latestOutput}",
                ]
            )
        if record.files:
            lines.extend(["", "三、交付文件"])
            lines.extend(f"- {item.name}（{item.who}）" for item in record.files)
        if skipped_names:
            lines.extend(
                [
                    "",
                    "以下文件因不可读取或超出附件大小限制未附加，请在工作台中查看：",
                    *[f"- {name}" for name in skipped_names],
                ]
            )
        section_open = "四" if record.files else "三"
        lines.extend(["", f"{section_open}、处理方式", f"请前往工作台验收：{deep_link}"])
        if request.note:
            lines.extend(["", "补充说明：", request.note])
        lines.extend(
            [
                "",
                "此致",
                "敬礼！",
                "",
                "麟鲤 AI 工作台",
                f"发送时间：{now_datetime()}",
            ]
        )
        return "\n".join(lines)

    @staticmethod
    def _html_body(record, event_id: str, request, completed_steps, skipped_names: list[str], deep_link: str) -> str:
        safe_link = escape(deep_link, quote=True)
        rows = "\n".join(
            f"""        <tr><td style=\"width:96px;padding:6px 0;color:#6b7280;\">{index}. {escape(step.title)}</td><td style=\"padding:6px 0;\"><strong>{escape(step.role)}</strong><br><span style=\"white-space:pre-wrap;\">{escape(step.latestOutput or '')}</span></td></tr>"""
            for index, step in enumerate(completed_steps, start=1)
        )
        files_block = ""
        section_open = "三"
        if record.files:
            section_open = "四"
            file_items = "".join(
                f"<li>{escape(item.name)}（{escape(item.who)}）</li>" for item in record.files
            )
            files_block = f"""
      <h3 style=\"margin:24px 0 12px;font-size:16px;color:#111827;\">三、交付文件</h3>
      <ul style=\"margin:0;padding-left:20px;\">{file_items}</ul>"""
        skipped_block = ""
        if skipped_names:
            skipped_items = "".join(f"<li>{escape(name)}</li>" for name in skipped_names)
            skipped_block = f"""
      <p style=\"margin:16px 0 8px;color:#92400e;\">以下文件因不可读取或超出附件大小限制未附加，请在工作台中查看：</p>
      <ul style=\"margin:0;padding-left:20px;color:#92400e;\">{skipped_items}</ul>"""
        note_block = ""
        if request.note:
            note_block = f"""
      <h3 style=\"margin:24px 0 12px;font-size:16px;color:#111827;\">补充说明</h3>
      <div style=\"white-space:pre-wrap;background:#f9fafb;border:1px solid #e5e7eb;border-radius:6px;padding:14px;\">{escape(request.note)}</div>"""
        return f"""<!doctype html>
<html>
  <body style=\"margin:0;padding:24px;background:#f6f8fb;color:#1f2937;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;line-height:1.7;\">
    <div style=\"max-width:720px;margin:0 auto;background:#ffffff;border:1px solid #e5e7eb;border-radius:8px;padding:28px;\">
      <p style=\"margin:0 0 16px;\">{escape(request.recipient_name)}，您好：</p>
      <p style=\"margin:0 0 20px;\">数字员工已完成本次任务执行，当前流程已进入待验收状态。请您审核以下交付内容，并在工作台中完成验收确认或反馈修改意见。</p>

      <h3 style=\"margin:24px 0 12px;font-size:16px;color:#111827;\">一、验收事项</h3>
      <table style=\"width:100%;border-collapse:collapse;font-size:14px;\">
        <tr><td style=\"width:96px;padding:6px 0;color:#6b7280;\">事项标题</td><td style=\"padding:6px 0;\">最终验收确认</td></tr>
        <tr><td style=\"padding:6px 0;color:#6b7280;\">所属任务</td><td style=\"padding:6px 0;\">{escape(record.summary.title)}</td></tr>
        <tr><td style=\"padding:6px 0;color:#6b7280;\">任务编号</td><td style=\"padding:6px 0;\">{escape(event_id)}</td></tr>
        <tr><td style=\"padding:6px 0;color:#6b7280;\">当前状态</td><td style=\"padding:6px 0;\">待验收</td></tr>
      </table>

      <h3 style=\"margin:24px 0 12px;font-size:16px;color:#111827;\">二、交付摘要</h3>
      <table style=\"width:100%;border-collapse:collapse;font-size:14px;\">{rows}</table>
{files_block}
{skipped_block}
      <h3 style=\"margin:24px 0 12px;font-size:16px;color:#111827;\">{section_open}、处理方式</h3>
      <p style=\"margin:0 0 20px;\">请前往工作台验收：<a href=\"{safe_link}\" style=\"color:#1f6fff;text-decoration:none;\">{escape(deep_link)}</a></p>
{note_block}
      <p style=\"margin:24px 0 0;\">此致<br>敬礼！</p>
      <p style=\"margin:20px 0 0;color:#374151;\">麟鲤 AI 工作台<br>发送时间：{escape(now_datetime())}</p>
    </div>
  </body>
</html>"""

    async def _audit_async(self, record, delivery: HumanConfirmationDelivery) -> None:
        await self.store.append_audit_entry_async(
            record.summary.id,
            record,
            AuditLogRecord(
                action="human_confirmation.email_sent"
                if delivery.status == "sent"
                else "human_confirmation.email_failed",
                at=now_datetime(),
                payload={
                    "delivery_id": delivery.id,
                    "recipient_email": delivery.recipient_email,
                    "status": delivery.status,
                    "attachments": delivery.attachment_names,
                    "trigger": delivery.trigger,
                    "workflow_run_id": delivery.workflow_run_id,
                    "source_node_id": delivery.source_node_id,
                },
            ),
        )
