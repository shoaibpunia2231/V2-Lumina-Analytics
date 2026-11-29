"""Concrete email providers (Mock, SMTP, Resend) and provider factory."""

import json
import logging
import smtplib
import threading
import urllib.error
import urllib.request
import uuid
from email.message import EmailMessage as StdEmailMessage
from email.utils import formataddr
from typing import List, Tuple

from app.core.config import settings
from app.services.email.base import (
    BaseEmailProvider,
    EmailDeliveryError,
    EmailMessage,
    EmailSendResult,
)

logger = logging.getLogger("app.services.email")


class MockEmailProvider(BaseEmailProvider):
    """In-memory mock email provider for development and automated testing."""

    provider_name = "mock"
    _lock = threading.Lock()
    sent_messages: List[Tuple[EmailMessage, EmailSendResult]] = []

    def send_email(self, message: EmailMessage) -> EmailSendResult:
        msg_id = f"mock-{uuid.uuid4()}"
        result = EmailSendResult(
            success=True,
            provider=self.provider_name,
            message_id=msg_id,
        )
        with self._lock:
            self.sent_messages.append((message, result))
            if len(self.sent_messages) > 500:
                self.sent_messages = self.sent_messages[-500:]

        logger.info(
            "Mock email queued",
            extra={
                "provider": self.provider_name,
                "message_id": msg_id,
                "subject": message.subject,
                "recipient_domain": message.to_email.split("@")[-1] if "@" in message.to_email else "unknown",
            },
        )
        return result

    @classmethod
    def clear_sent(cls) -> None:
        with cls._lock:
            cls.sent_messages.clear()


class SMTPEmailProvider(BaseEmailProvider):
    """Standard SMTP email provider supporting TLS and authenticated relay."""

    provider_name = "smtp"

    def send_email(self, message: EmailMessage) -> EmailSendResult:
        if not settings.SMTP_HOST:
            raise EmailDeliveryError("SMTP_HOST is not configured for SMTP email delivery.")

        from_email = message.from_email or settings.EMAIL_FROM_ADDRESS
        from_name = message.from_name or settings.EMAIL_FROM_NAME

        mime_msg = StdEmailMessage()
        mime_msg["Subject"] = message.subject
        mime_msg["From"] = formataddr((from_name, from_email))
        mime_msg["To"] = message.to_email
        if message.cc:
            mime_msg["Cc"] = ", ".join(message.cc)
        if message.reply_to:
            mime_msg["Reply-To"] = message.reply_to

        mime_msg.set_content(message.text_body or message.subject)
        mime_msg.add_alternative(message.html_body, subtype="html")

        try:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
                if settings.SMTP_USE_TLS:
                    server.starttls()
                if settings.SMTP_USER and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.send_message(mime_msg)
        except Exception as exc:
            logger.error("SMTP email delivery failed: %s", type(exc).__name__)
            raise EmailDeliveryError(f"SMTP delivery failed: {type(exc).__name__}") from exc

        msg_id = str(mime_msg.get("Message-ID") or f"smtp-{uuid.uuid4()}")
        return EmailSendResult(success=True, provider=self.provider_name, message_id=msg_id)


class ResendEmailProvider(BaseEmailProvider):
    """Resend HTTPS API email provider using stdlib urllib (no extra dependencies)."""

    provider_name = "resend"
    API_URL = "https://api.resend.com/emails"

    def send_email(self, message: EmailMessage) -> EmailSendResult:
        if not settings.RESEND_API_KEY:
            raise EmailDeliveryError("RESEND_API_KEY is not configured for Resend email delivery.")

        from_email = message.from_email or settings.EMAIL_FROM_ADDRESS
        from_name = message.from_name or settings.EMAIL_FROM_NAME

        payload = {
            "from": f"{from_name} <{from_email}>",
            "to": [message.to_email],
            "subject": message.subject,
            "html": message.html_body,
        }
        if message.text_body:
            payload["text"] = message.text_body
        if message.reply_to:
            payload["reply_to"] = message.reply_to

        body_bytes = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self.API_URL,
            data=body_bytes,
            method="POST",
            headers={
                "Authorization": f"Bearer {settings.RESEND_API_KEY}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw = resp.read().decode("utf-8")
                parsed = json.loads(raw) if raw else {}
                return EmailSendResult(
                    success=True,
                    provider=self.provider_name,
                    message_id=parsed.get("id") or f"resend-{uuid.uuid4()}",
                )
        except urllib.error.HTTPError as exc:
            logger.error("Resend API returned HTTP %s", exc.code)
            raise EmailDeliveryError(f"Resend delivery failed with status {exc.code}.") from exc
        except Exception as exc:
            logger.error("Resend email delivery failed: %s", type(exc).__name__)
            raise EmailDeliveryError(f"Resend delivery failed: {type(exc).__name__}") from exc


def get_email_provider(provider_name: str | None = None) -> BaseEmailProvider:
    """Resolve configured email provider instance safely."""
    selected = (provider_name or settings.EMAIL_PROVIDER or "mock").strip().lower()
    if selected == "smtp":
        return SMTPEmailProvider()
    if selected == "resend":
        return ResendEmailProvider()
    return MockEmailProvider()

