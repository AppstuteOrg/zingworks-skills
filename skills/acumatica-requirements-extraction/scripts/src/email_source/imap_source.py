from __future__ import annotations

import email
import imaplib
import re
from email.header import decode_header
from email.message import Message
from email.utils import parsedate_to_datetime
from typing import cast

from ..models import Attachment, EmailMessage, EmailSummary
from .base import EmailSource

URL_RE = re.compile(r"https?://[^\s<>\"']+")


class ImapEmailSource(EmailSource):
    def __init__(self, host: str, user: str, app_password: str, mailbox: str = "INBOX"):
        self._host = host
        self._user = user
        self._password = app_password
        self._mailbox = mailbox

    def search(
        self, subject_keywords: list[str], sender_emails: list[str] | None = None
    ) -> list[EmailSummary]:
        # Match each keyword in EITHER subject or body, not subject alone --
        # a real requirement candidate was confirmed missed otherwise (its
        # subject didn't contain the keyword, only its body did).
        criteria = _or_fold([_subject_or_body_unit(k) for k in subject_keywords if k])
        if sender_emails:
            criteria += _or_criteria("FROM", sender_emails)
        if not criteria:
            return []

        with imaplib.IMAP4_SSL(self._host) as conn:
            conn.login(self._user, self._password)
            conn.select(self._mailbox, readonly=True)
            status, data = conn.search(None, *criteria)
            if status != "OK" or not data or not data[0]:
                return []
            uids = data[0].split()

            summaries = []
            for uid in uids:
                status, msg_data = conn.fetch(
                    uid.decode("ascii"),
                    "(BODY.PEEK[HEADER.FIELDS (SUBJECT FROM DATE MESSAGE-ID)])",
                )
                if status != "OK" or not msg_data or not isinstance(msg_data[0], tuple):
                    continue
                header_bytes = msg_data[0][1]
                header_msg = email.message_from_bytes(header_bytes)
                date_header = header_msg.get("Date")
                message_id = header_msg.get("Message-ID", "")
                if not message_id:
                    continue  # can't be fetched later without one -- skip rather than return a dead end
                summaries.append(
                    EmailSummary(
                        message_id=message_id,
                        subject=_decode_header_value(header_msg.get("Subject", "")),
                        sender=_decode_header_value(header_msg.get("From", "")),
                        date=parsedate_to_datetime(date_header) if date_header else None,
                    )
                )
        return summaries

    def fetch_by_message_id(self, message_id: str) -> EmailMessage | None:
        """Looks a message up by its RFC822 Message-ID header (e.g.
        "<CAFx...@mail.gmail.com>") rather than an IMAP UID.

        This is the bridge between Claude's native Gmail MCP connector
        (which triages mail and hands back standard headers, not IMAP UIDs)
        and this tool's own IMAP-based fetch: Message-ID is the one
        identifier that means the same thing on both sides, since it's set
        by the sending server and travels with the message regardless of
        which protocol later reads it.
        """
        message_id = message_id.strip()
        if not (message_id.startswith("<") and message_id.endswith(">")):
            message_id = f"<{message_id.strip('<>')}>"

        with imaplib.IMAP4_SSL(self._host) as conn:
            conn.login(self._user, self._password)
            conn.select(self._mailbox, readonly=True)
            status, data = conn.search(None, "HEADER", "Message-ID", f'"{message_id}"')
            if status != "OK" or not data or not data[0]:
                return None
            uid = data[0].split()[0]
            status, msg_data = conn.fetch(uid.decode("ascii"), "(RFC822)")
            if status != "OK" or not msg_data or not isinstance(msg_data[0], tuple):
                return None
            raw = msg_data[0][1]
        return _parse_email(raw)


def _or_criteria(field: str, values: list[str]) -> list[str]:
    """Builds an IMAP search-key list matching ANY of `values` for `field`,
    e.g. ["requirement", "feature"] -> ["OR", "SUBJECT", '"requirement"',
    "SUBJECT", '"feature"']. A single value needs no OR wrapper."""
    values = [v for v in values if v]
    if not values:
        return []
    quoted = [f'"{v}"' for v in values]
    if len(quoted) == 1:
        return [field, quoted[0]]
    *head, last = quoted
    criteria: list[str] = []
    for v in head:
        criteria += ["OR", field, v]
    criteria += [field, last]
    return criteria


def _subject_or_body_unit(value: str) -> list[str]:
    """One self-contained IMAP search-key matching `value` in either the
    subject or the body: ["OR", "SUBJECT", '"value"', "BODY", '"value"'].
    IMAP's grammar lets a search-key be an OR of two simpler search-keys, so
    this whole 5-token list parses as a single unit when folded by
    `_or_fold` below -- each operand self-delimits by consuming exactly the
    tokens its own form requires, however deeply nested."""
    q = f'"{value}"'
    return ["OR", "SUBJECT", q, "BODY", q]


def _or_fold(units: list[list[str]]) -> list[str]:
    """ORs together a list of search-key units (each already a complete,
    self-delimiting token list, e.g. from `_subject_or_body_unit`), the
    same way `_or_criteria` ORs together plain field/value pairs."""
    if not units:
        return []
    if len(units) == 1:
        return units[0]
    return ["OR"] + units[0] + _or_fold(units[1:])


def _parse_email(raw: bytes) -> EmailMessage:
    msg = email.message_from_bytes(raw)
    subject = _decode_header_value(msg.get("Subject", ""))
    sender = _decode_header_value(msg.get("From", ""))
    date_header = msg.get("Date")
    date = parsedate_to_datetime(date_header) if date_header else None

    body_text_parts: list[str] = []
    attachments: list[Attachment] = []

    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            disposition = str(part.get("Content-Disposition") or "").lower()
            filename = part.get_filename()

            if filename and "attachment" in disposition:
                payload = cast(bytes, part.get_payload(decode=True) or b"")
                attachments.append(
                    Attachment(
                        filename=_decode_header_value(filename),
                        content_type=content_type,
                        data=payload,
                    )
                )
            elif content_type == "text/plain" and "attachment" not in disposition:
                body_text_parts.append(_decode_payload(part))
            elif content_type == "text/html" and "attachment" not in disposition and not body_text_parts:
                body_text_parts.append(_html_to_text(_decode_payload(part)))
    else:
        text = _decode_payload(msg)
        if msg.get_content_type() == "text/html":
            text = _html_to_text(text)
        body_text_parts.append(text)

    body_text = "\n".join(p for p in body_text_parts if p).strip()
    links = sorted(set(URL_RE.findall(body_text)))

    return EmailMessage(
        message_id=msg.get("Message-ID", ""),
        subject=subject,
        sender=sender,
        date=date,
        body_text=body_text,
        attachments=attachments,
        links=links,
    )


def _decode_payload(part: Message) -> str:
    charset = part.get_content_charset() or "utf-8"
    payload = cast(bytes, part.get_payload(decode=True) or b"")
    return payload.decode(charset, errors="replace")


def _decode_header_value(value: str) -> str:
    decoded_parts = decode_header(value)
    out = []
    for part, encoding in decoded_parts:
        if isinstance(part, bytes):
            out.append(part.decode(encoding or "utf-8", errors="replace"))
        else:
            out.append(part)
    # Folded headers (RFC 2822) can leave literal CRLF + whitespace between
    # decoded words -- collapse that to single spaces rather than leaking
    # it into subject/sender strings callers display or store verbatim.
    return re.sub(r"\s+", " ", "".join(out)).strip()


def _html_to_text(html: str) -> str:
    from bs4 import BeautifulSoup

    return BeautifulSoup(html, "html.parser").get_text(separator="\n")
