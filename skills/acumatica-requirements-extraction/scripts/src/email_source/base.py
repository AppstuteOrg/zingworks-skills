from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import EmailMessage, EmailSummary


class EmailSource(ABC):
    """Where emails come from. IMAP for V1; a Gmail API implementation can
    be dropped in later behind this same interface (push notifications,
    label-based search) without touching the rest of the pipeline."""

    @abstractmethod
    def search(
        self, subject_keywords: list[str], sender_emails: list[str] | None = None
    ) -> list[EmailSummary]:
        """Any-of-subject-keywords AND any-of-sender-emails (senders optional).
        Mainly for manual/standalone use -- the MCP server's main path is
        fetch_by_message_id, since the calling agent typically already
        triaged candidates via its own Gmail connector."""

    @abstractmethod
    def fetch_by_message_id(self, message_id: str) -> EmailMessage | None:
        """Fetch by the RFC822 Message-ID header -- the identifier that's
        stable across IMAP and Gmail API, so a calling agent that triaged
        mail via its own Gmail connector can hand this tool a Message-ID
        rather than needing our IMAP-specific UID."""
