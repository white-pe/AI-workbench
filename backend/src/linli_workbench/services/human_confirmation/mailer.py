from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from email.message import EmailMessage
from email.utils import formataddr
import smtplib
import time

from linli_workbench.core.config import Settings
from linli_workbench.core.exceptions import ConflictError
from linli_workbench.observability.metrics import alerts, metrics


@dataclass(frozen=True)
class MailAttachment:
    filename: str
    content: bytes
    mime_type: str = "application/octet-stream"


@dataclass(frozen=True)
class ConfirmationMail:
    recipient_email: str
    recipient_name: str
    subject: str
    body: str
    html_body: str | None = None
    attachments: list[MailAttachment] = field(default_factory=list)


class SmtpMailer:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def send(self, mail: ConfirmationMail) -> None:
        if not self.settings.smtp_enabled:
            metrics.inc("smtp.deliveries.total", status="not_configured")
            alerts.emit(
                "smtp_not_configured",
                "SMTP 未配置，无法发送确认邮件",
                recipient=mail.recipient_email,
            )
            raise ConflictError("未配置邮件服务，请设置 SMTP_HOST 与 SMTP_FROM_EMAIL")
        started = time.perf_counter()
        try:
            await asyncio.to_thread(self._send_sync, mail)
        except Exception as exc:
            duration_ms = (time.perf_counter() - started) * 1000
            metrics.inc("smtp.deliveries.total", status="failed")
            metrics.observe_ms("smtp.delivery.duration_ms", duration_ms, status="failed")
            alerts.emit(
                "smtp_delivery_failed",
                "SMTP 邮件发送失败",
                recipient=mail.recipient_email,
                error=str(exc)[:500],
            )
            raise
        duration_ms = (time.perf_counter() - started) * 1000
        metrics.inc("smtp.deliveries.total", status="ok")
        metrics.observe_ms("smtp.delivery.duration_ms", duration_ms, status="ok")

    def _send_sync(self, mail: ConfirmationMail) -> None:
        message = EmailMessage()
        message["Subject"] = mail.subject
        message["From"] = formataddr(
            (self.settings.smtp_from_name, self.settings.smtp_from_email or "")
        )
        message["To"] = formataddr((mail.recipient_name, mail.recipient_email))
        message.set_content(mail.body)
        if mail.html_body:
            message.add_alternative(mail.html_body, subtype="html")
        for attachment in mail.attachments:
            main_type, _, sub_type = attachment.mime_type.partition("/")
            if not sub_type:
                main_type, sub_type = "application", "octet-stream"
            message.add_attachment(
                attachment.content,
                maintype=main_type,
                subtype=sub_type,
                filename=attachment.filename,
            )

        smtp_cls = smtplib.SMTP_SSL if self.settings.smtp_use_ssl else smtplib.SMTP
        with smtp_cls(
            self.settings.smtp_host,
            self.settings.smtp_port,
            timeout=self.settings.smtp_timeout_seconds,
        ) as smtp:
            if self.settings.smtp_use_tls and not self.settings.smtp_use_ssl:
                smtp.starttls()
            if self.settings.smtp_username:
                smtp.login(self.settings.smtp_username, self.settings.smtp_password or "")
            smtp.send_message(message)
