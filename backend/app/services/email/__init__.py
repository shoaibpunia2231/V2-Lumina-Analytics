"""Email provider abstraction and HTML template rendering for Lumina Analytics."""

from app.services.email.base import (
    BaseEmailProvider,
    EmailDeliveryError,
    EmailMessage,
    EmailSendResult,
)
from app.services.email.providers import (
    MockEmailProvider,
    ResendEmailProvider,
    SMTPEmailProvider,
    get_email_provider,
)
from app.services.email.templates import render_email_template

__all__ = [
    "BaseEmailProvider",
    "EmailDeliveryError",
    "EmailMessage",
    "EmailSendResult",
    "MockEmailProvider",
    "ResendEmailProvider",
    "SMTPEmailProvider",
    "get_email_provider",
    "render_email_template",
]

