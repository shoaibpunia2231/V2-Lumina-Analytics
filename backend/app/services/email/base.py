"""Base email provider contracts and domain exceptions."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, List, Optional


class EmailDeliveryError(Exception):
    """Raised when an email provider fails to deliver a message."""


@dataclass
class EmailMessage:
    """Structured outbound email payload."""

    to_email: str
    subject: str
    html_body: str
    text_body: Optional[str] = None
    from_email: Optional[str] = None
    from_name: Optional[str] = None
    reply_to: Optional[str] = None
    tags: Dict[str, str] = field(default_factory=dict)
    cc: List[str] = field(default_factory=list)


@dataclass
class EmailSendResult:
    """Outcome metadata returned by an email provider."""

    success: bool
    provider: str
    message_id: Optional[str] = None
    error: Optional[str] = None


class BaseEmailProvider(ABC):
    """Abstract provider interface for sending transactional emails."""

    provider_name: str = "base"

    @abstractmethod
    def send_email(self, message: EmailMessage) -> EmailSendResult:
        """Send an email and return delivery metadata."""

