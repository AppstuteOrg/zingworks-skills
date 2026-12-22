from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Attachment:
    filename: str
    content_type: str
    data: bytes


@dataclass
class EmailMessage:
    message_id: str
    subject: str
    sender: str
    date: datetime | None
    body_text: str
    attachments: list[Attachment] = field(default_factory=list)
    links: list[str] = field(default_factory=list)


@dataclass
class EmailSummary:
    """Lightweight match from a search — headers only, no body/attachments.
    Carries message_id (not the IMAP uid) since that's the identifier a
    caller uses with fetch_by_message_id -- the server never exposes its
    internal IMAP uid externally."""

    message_id: str
    subject: str
    sender: str
    date: datetime | None
