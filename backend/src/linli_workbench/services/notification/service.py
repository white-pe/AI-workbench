from __future__ import annotations

from dataclasses import dataclass
from html import escape
import logging
from typing import Any, Literal
from uuid import uuid4

from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError

from linli_workbench.core.config import get_settings
from linli_workbench.domain.workflow_spec import AuditLogRecord
from linli_workbench.persistence.db import models as m
from linli_workbench.persistence.db.engine import get_async_session_factory
from linli_workbench.persistence.memory_store import get_store, now_datetime
from linli_workbench.persistence.records import EventRecord
from linli_workbench.realtime.connection_manager import get_ws_manager
from linli_workbench.schemas.workbench import MessageMention
from linli_workbench.services.human_confirmation.mailer import ConfirmationMail, SmtpMailer
from linli_workbench.services.mention_targets import human_user_id_from_member_id

logger = logging.getLogger(__name__)

_EMAIL_SETTING = Literal["human", "collab"]
_TASK_SNIPPET_MAX = 200


@dataclass
class NotificationRecipient:
    user_id: int | None
    email: str | None
    name: str


class NotificationService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.ws = get_ws_manager()
        self.mailer = SmtpMailer(self.settings)

    async def notify_pending_human_action(self, event_id: str, record: EventRecord, action: dict[str, Any]) -> None:
        pending_action_id = str(action.get("id") or "")
        if not pending_action_id:
            return

        owner = await self._lookup_user(user_id=record.created_by_user_id)
        hinted = await self._recipient_from_agent_result(record, action)
        recipients: list[NotificationRecipient] = []
        for item in (owner, hinted):
            if item is None:
                continue
            if item.user_id is not None and any(existing.user_id == item.user_id for existing in recipients):
                continue
            recipients.append(item)

        if not recipients:
            return

        title = f"节点待人工确认：{self._node_title(record, action.get('nodeId'))}"
        summary = str(action.get("summary") or "该节点需要人工确认后继续。")
        for recipient in recipients:
            email_status = await self._send_human_action_mail(
                recipient, record, event_id, title, summary
            )
            created = await self._create_notification_row(
                recipient=recipient,
                event_id=event_id,
                pending_action_id=pending_action_id,
                title=title,
                summary=summary,
                email_status=email_status,
            )
            if created:
                await self.ws.broadcast_user(
                    str(recipient.user_id),
                    "notification.created",
                    self._notification_ws_payload(created),
                )
                await get_store().append_audit_entry_async(
                    event_id,
                    record,
                    AuditLogRecord(
                        action="notification.created",
                        at=now_datetime(),
                        payload={
                            "notification_id": created.id,
                            "event_id": event_id,
                            "pending_action_id": pending_action_id,
                            "user_id": recipient.user_id,
                        },
                    ),
                )

    async def lookup_user_recipient(self, user_id: int | None) -> NotificationRecipient | None:
        if user_id is None:
            return None
        return await self._lookup_user(user_id=user_id)

    async def human_email_enabled(self, recipient: NotificationRecipient) -> bool:
        return await self._email_enabled(recipient, "human")

    async def notify_event_invited(
        self,
        event_id: str,
        record: EventRecord,
        *,
        invitee_user_ids: list[int],
        creator_user_id: int,
        task_snippet: str = "",
    ) -> None:
        if not invitee_user_ids:
            return

        creator = await self._lookup_user(user_id=creator_user_id)
        creator_name = creator.name if creator else f"用户{creator_user_id}"
        title = f"{creator_name} 邀请你协作「{record.summary.title}」"
        summary = "你已被加入任务协作者，可在工作台查看并参与协作。"
        snippet = task_snippet.strip()
        if len(snippet) > _TASK_SNIPPET_MAX:
            snippet = f"{snippet[:_TASK_SNIPPET_MAX]}…"

        for uid in invitee_user_ids:
            recipient = await self._lookup_user(user_id=uid)
            if recipient is None or recipient.user_id is None:
                continue
            email_status = await self._send_collab_invite_mail(
                recipient,
                record,
                event_id,
                creator_name=creator_name,
                task_snippet=snippet,
            )
            created = await self._create_notification_row(
                recipient=recipient,
                event_id=event_id,
                pending_action_id="",
                title=title,
                summary=summary,
                email_status=email_status,
                kind="event_invited",
            )
            if created:
                await self.ws.broadcast_user(
                    str(recipient.user_id),
                    "notification.created",
                    self._notification_ws_payload(created),
                )

    async def notify_message_mentions(
        self,
        event_id: str,
        record: EventRecord,
        *,
        message_text: str,
        mentions: list[MessageMention],
        sender_user_id: int | None,
        sender_display_name: str | None = None,
    ) -> None:
        if not mentions:
            return

        human_mentions = [m for m in mentions if m.target_kind == "user"]
        if not human_mentions:
            return

        sender = await self._lookup_user(user_id=sender_user_id) if sender_user_id is not None else None
        sender_name = (
            sender_display_name
            or (sender.name if sender else None)
            or self.settings.demo_user_name
        )
        snippet = message_text.strip()
        if len(snippet) > 120:
            snippet = f"{snippet[:120]}…"

        seen_user_ids: set[int] = set()
        for mention in human_mentions:
            uid = human_user_id_from_member_id(mention.target_id)
            if uid is None or uid in seen_user_ids:
                continue
            if sender_user_id is not None and uid == sender_user_id:
                continue
            seen_user_ids.add(uid)

            recipient = await self._lookup_user(user_id=uid)
            if recipient is None or recipient.user_id is None:
                continue

            settings_row = await self._user_settings(recipient.user_id)
            if settings_row is not None and not settings_row.notify_web_enabled:
                continue

            title = f"{sender_name} 在「{record.summary.title}」中提到了你"
            summary = snippet or "点击查看消息。"
            created = await self._create_notification_row(
                recipient=recipient,
                event_id=event_id,
                pending_action_id="",
                title=title,
                summary=summary,
                email_status="skipped",
                kind="message_mention",
            )
            if created:
                await self.ws.broadcast_user(
                    str(recipient.user_id),
                    "notification.created",
                    self._notification_ws_payload(created),
                )

    async def _recipient_from_agent_result(
        self,
        record: EventRecord,
        action: dict[str, Any],
    ) -> NotificationRecipient | None:
        email = None
        name = "处理人"
        run = record.workflow_runs[-1] if record.workflow_runs else None
        node_id = action.get("nodeId")
        if run and node_id and node_id in run.node_results:
            data = run.node_results[node_id].structuredData
            if isinstance(data, dict):
                email, name = self._extract_recipient(data)
        if email is None:
            handoff = action.get("handoff")
            if isinstance(handoff, dict):
                email, name = self._extract_recipient(handoff)
        if email is None:
            return None
        user = await self._lookup_user(email=email)
        if user is not None:
            return user
        return NotificationRecipient(user_id=None, email=email, name=name)

    @staticmethod
    def _extract_recipient(data: dict[str, Any]) -> tuple[str | None, str]:
        candidates: list[dict[str, Any]] = []
        for key in ("humanConfirmation", "human_confirmation", "finalReviewer", "final_reviewer"):
            value = data.get(key)
            if isinstance(value, dict):
                candidates.append(value)
        candidates.append(data)
        for candidate in candidates:
            email = next(
                (
                    candidate.get(key)
                    for key in ("recipientEmail", "recipient_email", "reviewerEmail", "reviewer_email", "email")
                    if isinstance(candidate.get(key), str)
                ),
                None,
            )
            if not email:
                continue
            name = next(
                (
                    candidate.get(key)
                    for key in ("recipientName", "recipient_name", "reviewerName", "reviewer_name", "name")
                    if isinstance(candidate.get(key), str)
                ),
                "处理人",
            )
            return email, name
        return None, "处理人"

    async def _lookup_user(self, *, user_id: int | None = None, email: str | None = None) -> NotificationRecipient | None:
        if user_id is None and not email:
            return None
        factory = get_async_session_factory()
        async with factory() as session:
            stmt = select(m.SysUserRow).where(
                and_(
                    m.SysUserRow.del_flag != "1",
                    or_(m.SysUserRow.status.is_(None), m.SysUserRow.status == "0"),
                )
            )
            if user_id is not None:
                stmt = stmt.where(m.SysUserRow.user_id == user_id)
            elif email:
                stmt = stmt.where(m.SysUserRow.email == email)
            row = (await session.execute(stmt.limit(1))).scalars().first()
            if row is None:
                return None
            return NotificationRecipient(
                user_id=row.user_id,
                email=row.email,
                name=row.nick_name or row.user_name or "处理人",
            )

    async def _user_settings(self, user_id: int) -> m.UserSettingsRow | None:
        factory = get_async_session_factory()
        async with factory() as session:
            return await session.get(m.UserSettingsRow, user_id)

    @staticmethod
    def _notification_ws_payload(row: m.NotificationRow) -> dict[str, Any]:
        return {
            "id": row.id,
            "eventId": row.event_id,
            "pendingActionId": row.pending_action_id,
            "kind": row.kind,
            "title": row.title,
            "summary": row.summary,
            "emailStatus": row.email_status,
            "read": row.read_at is not None,
            "createdAt": now_datetime(),
        }

    async def _email_enabled(
        self,
        recipient: NotificationRecipient,
        setting: _EMAIL_SETTING,
    ) -> bool:
        if recipient.email is None or not self.settings.smtp_enabled:
            return False
        if recipient.user_id is None:
            return True
        settings_row = await self._user_settings(recipient.user_id)
        if settings_row is None:
            return False
        if setting == "human":
            return bool(settings_row.notify_email_enabled)
        return bool(settings_row.notify_collab_email_enabled)

    async def _send_mail_with_setting(
        self,
        recipient: NotificationRecipient,
        *,
        setting: _EMAIL_SETTING,
        subject: str,
        body: str,
        html_body: str,
        event_id: str,
    ) -> str:
        if recipient.email is None or not self.settings.smtp_enabled:
            return "skipped"
        if not await self._email_enabled(recipient, setting):
            return "skipped"
        deep_link = self.settings.workbench_event_url(event_id)
        if not (self.settings.workbench_public_base_url or "").strip():
            logger.warning(
                "LINLI_WORKBENCH_PUBLIC_BASE_URL 未配置，通知邮件使用相对链接 %s",
                deep_link,
            )
        try:
            await self.mailer.send(
                ConfirmationMail(
                    recipient_email=recipient.email,
                    recipient_name=recipient.name,
                    subject=subject,
                    body=body,
                    html_body=html_body,
                )
            )
            return "sent"
        except Exception as exc:  # noqa: BLE001
            logger.exception("notification email failed: %s", exc)
            return "failed"

    async def _send_human_action_mail(
        self,
        recipient: NotificationRecipient,
        record: EventRecord,
        event_id: str,
        title: str,
        summary: str,
    ) -> str:
        deep_link = self.settings.workbench_event_url(event_id)
        return await self._send_mail_with_setting(
            recipient,
            setting="human",
            subject=f"[待处理] {title}",
            body=self._pending_human_action_mail_body(
                recipient=recipient,
                record=record,
                event_id=event_id,
                title=title,
                summary=summary,
                deep_link=deep_link,
            ),
            html_body=self._pending_human_action_mail_html(
                recipient=recipient,
                record=record,
                event_id=event_id,
                title=title,
                summary=summary,
                deep_link=deep_link,
            ),
            event_id=event_id,
        )

    async def _send_collab_invite_mail(
        self,
        recipient: NotificationRecipient,
        record: EventRecord,
        event_id: str,
        *,
        creator_name: str,
        task_snippet: str,
    ) -> str:
        task_title = record.summary.title
        subject = f"[协作邀请] {creator_name} 邀请你协作「{task_title}」"
        deep_link = self.settings.workbench_event_url(event_id)
        return await self._send_mail_with_setting(
            recipient,
            setting="collab",
            subject=subject,
            body=self._event_invited_mail_body(
                recipient=recipient,
                event_id=event_id,
                task_title=task_title,
                creator_name=creator_name,
                task_snippet=task_snippet,
                deep_link=deep_link,
            ),
            html_body=self._event_invited_mail_html(
                recipient=recipient,
                event_id=event_id,
                task_title=task_title,
                creator_name=creator_name,
                task_snippet=task_snippet,
                deep_link=deep_link,
            ),
            event_id=event_id,
        )

    async def _create_notification_row(
        self,
        *,
        recipient: NotificationRecipient,
        event_id: str,
        pending_action_id: str,
        title: str,
        summary: str,
        email_status: str,
        kind: str = "human_action_required",
    ) -> m.NotificationRow | None:
        if recipient.user_id is None:
            return None
        row = m.NotificationRow(
            id=f"ntf-{uuid4().hex[:12]}",
            user_id=recipient.user_id,
            event_id=event_id,
            pending_action_id=pending_action_id,
            kind=kind,
            title=title,
            summary=summary,
            email_status=email_status,
        )
        factory = get_async_session_factory()
        async with factory() as session:
            async with session.begin():
                session.add(row)
                try:
                    await session.flush()
                except IntegrityError:
                    return None
        return row

    @staticmethod
    def _node_title(record: EventRecord, node_id: str | None) -> str:
        if not node_id:
            return "未知节点"
        for step in record.workflow:
            if step.nodeId == node_id:
                return step.title
        return node_id

    @staticmethod
    def _pending_human_action_mail_body(
        *,
        recipient: NotificationRecipient,
        record: EventRecord,
        event_id: str,
        title: str,
        summary: str,
        deep_link: str,
    ) -> str:
        node_title = title.removeprefix("节点待人工确认：")
        lines = [
            f"{recipient.name}，您好：",
            "",
            (
                "您有一项麟鲤 AI 工作台任务需要人工确认。"
                "为保证后续流程准确推进，请您审核以下节点结果，并在工作台中提交确认或修改意见。"
            ),
            "",
            "一、待处理事项",
            f"事项标题：{title}",
            f"所属任务：{record.summary.title}",
            f"任务编号：{event_id}",
            f"确认节点：{node_title}",
            "",
            "二、节点内容",
            summary,
            "",
            "三、处理方式",
            f"请前往工作台处理：{deep_link}",
            "",
            "此致",
            "敬礼！",
            "",
            "麟鲤 AI 工作台",
            f"发送时间：{now_datetime()}",
        ]
        return "\n".join(lines)

    @staticmethod
    def _pending_human_action_mail_html(
        *,
        recipient: NotificationRecipient,
        record: EventRecord,
        event_id: str,
        title: str,
        summary: str,
        deep_link: str,
    ) -> str:
        node_title = title.removeprefix("节点待人工确认：")
        safe_link = escape(deep_link, quote=True)
        return f"""<!doctype html>
<html>
  <body style="margin:0;padding:24px;background:#f6f8fb;color:#1f2937;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;line-height:1.7;">
    <div style="max-width:720px;margin:0 auto;background:#ffffff;border:1px solid #e5e7eb;border-radius:8px;padding:28px;">
      <p style="margin:0 0 16px;">{escape(recipient.name)}，您好：</p>
      <p style="margin:0 0 20px;">您有一项麟鲤 AI 工作台任务需要人工确认。为保证后续流程准确推进，请您审核以下节点结果，并在工作台中提交确认或修改意见。</p>

      <h3 style="margin:24px 0 12px;font-size:16px;color:#111827;">一、待处理事项</h3>
      <table style="width:100%;border-collapse:collapse;font-size:14px;">
        <tr><td style="width:96px;padding:6px 0;color:#6b7280;">事项标题</td><td style="padding:6px 0;">{escape(title)}</td></tr>
        <tr><td style="padding:6px 0;color:#6b7280;">所属任务</td><td style="padding:6px 0;">{escape(record.summary.title)}</td></tr>
        <tr><td style="padding:6px 0;color:#6b7280;">任务编号</td><td style="padding:6px 0;">{escape(event_id)}</td></tr>
        <tr><td style="padding:6px 0;color:#6b7280;">确认节点</td><td style="padding:6px 0;">{escape(node_title)}</td></tr>
      </table>

      <h3 style="margin:24px 0 12px;font-size:16px;color:#111827;">二、节点内容</h3>
      <div style="white-space:pre-wrap;background:#f9fafb;border:1px solid #e5e7eb;border-radius:6px;padding:14px;">{escape(summary)}</div>

      <h3 style="margin:24px 0 12px;font-size:16px;color:#111827;">三、处理方式</h3>
      <p style="margin:0 0 20px;">请前往工作台处理：<a href="{safe_link}" style="color:#1f6fff;text-decoration:none;">{escape(deep_link)}</a></p>

      <p style="margin:24px 0 0;">此致<br>敬礼！</p>
      <p style="margin:20px 0 0;color:#374151;">麟鲤 AI 工作台<br>发送时间：{escape(now_datetime())}</p>
    </div>
  </body>
</html>"""

    @staticmethod
    def _event_invited_mail_body(
        *,
        recipient: NotificationRecipient,
        event_id: str,
        task_title: str,
        creator_name: str,
        task_snippet: str,
        deep_link: str,
    ) -> str:
        lines = [
            f"{recipient.name}，您好：",
            "",
            f"{creator_name} 邀请您加入麟鲤 AI 工作台协作任务。",
            "您已成为该任务的协作者，可查看对话、参与讨论并协作推进任务。",
            "",
            "一、任务信息",
            f"任务名称：{task_title}",
            f"任务编号：{event_id}",
            f"邀请人：{creator_name}",
        ]
        if task_snippet:
            lines.extend(["", "二、任务描述", task_snippet])
        section_open = "三" if task_snippet else "二"
        lines.extend(
            [
                "",
                f"{section_open}、进入工作台",
                f"请前往工作台参与协作：{deep_link}",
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
    def _event_invited_mail_html(
        *,
        recipient: NotificationRecipient,
        event_id: str,
        task_title: str,
        creator_name: str,
        task_snippet: str,
        deep_link: str,
    ) -> str:
        safe_link = escape(deep_link, quote=True)
        snippet_block = ""
        if task_snippet:
            snippet_block = f"""
      <h3 style="margin:24px 0 12px;font-size:16px;color:#111827;">二、任务描述</h3>
      <div style="white-space:pre-wrap;background:#f9fafb;border:1px solid #e5e7eb;border-radius:6px;padding:14px;">{escape(task_snippet)}</div>"""
        section_open = "三" if task_snippet else "二"
        return f"""<!doctype html>
<html>
  <body style="margin:0;padding:24px;background:#f6f8fb;color:#1f2937;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;line-height:1.7;">
    <div style="max-width:720px;margin:0 auto;background:#ffffff;border:1px solid #e5e7eb;border-radius:8px;padding:28px;">
      <p style="margin:0 0 16px;">{escape(recipient.name)}，您好：</p>
      <p style="margin:0 0 20px;">{escape(creator_name)} 邀请您加入麟鲤 AI 工作台协作任务。您已成为该任务的协作者，可查看对话、参与讨论并协作推进任务。</p>

      <h3 style="margin:24px 0 12px;font-size:16px;color:#111827;">一、任务信息</h3>
      <table style="width:100%;border-collapse:collapse;font-size:14px;">
        <tr><td style="width:96px;padding:6px 0;color:#6b7280;">任务名称</td><td style="padding:6px 0;">{escape(task_title)}</td></tr>
        <tr><td style="padding:6px 0;color:#6b7280;">任务编号</td><td style="padding:6px 0;">{escape(event_id)}</td></tr>
        <tr><td style="padding:6px 0;color:#6b7280;">邀请人</td><td style="padding:6px 0;">{escape(creator_name)}</td></tr>
      </table>
{snippet_block}
      <h3 style="margin:24px 0 12px;font-size:16px;color:#111827;">{section_open}、进入工作台</h3>
      <p style="margin:0 0 20px;">请前往工作台参与协作：<a href="{safe_link}" style="color:#1f6fff;text-decoration:none;">{escape(deep_link)}</a></p>

      <p style="margin:24px 0 0;">此致<br>敬礼！</p>
      <p style="margin:20px 0 0;color:#374151;">麟鲤 AI 工作台<br>发送时间：{escape(now_datetime())}</p>
    </div>
  </body>
</html>"""


_service: NotificationService | None = None


def reset_notification_service() -> None:
    global _service
    _service = None


def get_notification_service() -> NotificationService:
    global _service
    if _service is None:
        _service = NotificationService()
    return _service
