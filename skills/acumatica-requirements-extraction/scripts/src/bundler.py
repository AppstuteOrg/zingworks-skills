"""Assembles the raw-extraction bundle for one email: everything needed for
requirement synthesis, with NO LLM call in this module at all.

This is the key design decision from the orchestrated-architecture plan:
synthesis happens in the calling agent (Claude, Cursor, ...), not here, so
it can reason over these raw artifacts *together with* its own memory
context (gBrain) in one pass. This module's only job is fetch + parse.

Kept independent of any MCP-specific types (no `mcp` imports) so the
extraction logic is testable on its own -- server.py is a thin wrapper that
converts `EmailBundle` into whatever content-block format the MCP SDK wants.
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from . import config
from .extractors.documents import extract_text
from .extractors.fathom import fetch_recording_for_link, find_fathom_links
from .extractors.video_frames import (
    extract_frames,
    format_timestamp,
    probe_duration_seconds,
    sample_timestamps,
)
from .models import Attachment, EmailMessage


@dataclass
class ImagePart:
    """One image to hand to the calling agent, with a label explaining
    what it is and where it's from (so the agent can cite it)."""

    label: str
    data: bytes
    mime_type: str


@dataclass
class EmailBundle:
    email: dict
    attachments: list[dict] = field(default_factory=list)
    fathom_recordings: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    images: list[ImagePart] = field(default_factory=list)


def build_bundle(message: EmailMessage) -> EmailBundle:
    bundle = EmailBundle(
        email={
            "subject": message.subject,
            "sender": message.sender,
            "date": str(message.date) if message.date else None,
            "body_text": message.body_text,
        }
    )

    for attachment in message.attachments:
        if attachment.content_type.startswith("image/"):
            bundle.attachments.append(
                {"filename": attachment.filename, "kind": "image", "note": "included as an image below"}
            )
            bundle.images.append(
                ImagePart(
                    label=f"Attached image: {attachment.filename}",
                    data=attachment.data,
                    mime_type=attachment.content_type,
                )
            )
        elif attachment.content_type.startswith("video/"):
            entry, images = extract_video_attachment(attachment)
            bundle.attachments.append(entry)
            bundle.images.extend(images)
        else:
            text = extract_text(attachment)
            if text:
                bundle.attachments.append({"filename": attachment.filename, "kind": "document", "text": text})
            else:
                bundle.attachments.append(
                    {"filename": attachment.filename, "kind": "unsupported", "content_type": attachment.content_type}
                )

    for link in find_fathom_links(message.body_text):
        recording_entry, images, warning = fetch_fathom_link(link)
        if warning:
            bundle.warnings.append(warning)
            continue
        bundle.fathom_recordings.append(recording_entry)
        bundle.images.extend(images)

    return bundle


def fetch_fathom_link(link: str) -> tuple[dict, list[ImagePart], str | None]:
    """The per-link Fathom fetch, usable standalone (given just a URL, no
    email involved at all) as well as from `build_bundle` above -- a Gmail
    MCP connector that already handed Claude the email body needs nothing
    else from this module to process a Fathom link it finds in that text."""
    try:
        recording = fetch_recording_for_link(link)
    except Exception as exc:  # noqa: BLE001 - one bad link shouldn't kill the whole bundle
        return {}, [], f"Fathom lookup failed for {link}: {exc}"

    recording_entry = {
        "share_url": recording.share_url,
        "title": recording.title,
        "summary_markdown": recording.summary_markdown,
        "transcript_text": recording.transcript_text,
        "video_frames_sampled": 0,
    }
    images: list[ImagePart] = []

    if recording.video_url and recording.duration_seconds:
        timestamps = sample_timestamps(
            recording.duration_seconds,
            max_frames=config.MAX_VIDEO_FRAMES,
            min_interval_seconds=config.VIDEO_FRAME_MIN_INTERVAL_SECONDS,
        )
        frames = extract_frames(recording.video_url, timestamps)
        recording_entry["video_frames_sampled"] = len(frames)
        for frame in frames:
            images.append(
                ImagePart(
                    label=(
                        f"Fathom video frame at {format_timestamp(frame.timestamp_seconds)} "
                        f"-- {recording.title or link}"
                    ),
                    data=frame.image_bytes,
                    mime_type="image/jpeg",
                )
            )

    return recording_entry, images, None


def extract_video_attachment(attachment: Attachment) -> tuple[dict, list[ImagePart]]:
    """Samples frames from a video file attached directly to an email (as
    opposed to a Fathom link in the body). Frames only -- no audio
    transcript, logged as a known gap (2026-10-19), since that needs real
    speech-to-text (e.g. Whisper), a heavier addition than reusing the
    frame-sampling code already built for Fathom recordings.

    ffmpeg needs a real file path, so the attachment bytes get written to a
    temp file for the duration of this call and removed afterward -- the
    bundle only ever holds the resulting JPEG frames, not the original
    video."""
    suffix = Path(attachment.filename).suffix or ".mp4"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(attachment.data)
        tmp_path = tmp.name

    try:
        duration = probe_duration_seconds(tmp_path)
        if not duration:
            return (
                {
                    "filename": attachment.filename,
                    "kind": "video",
                    "content_type": attachment.content_type,
                    "note": "could not determine duration -- no frames sampled",
                },
                [],
            )

        timestamps = sample_timestamps(
            duration,
            max_frames=config.MAX_VIDEO_FRAMES,
            min_interval_seconds=config.VIDEO_FRAME_MIN_INTERVAL_SECONDS,
        )
        frames = extract_frames(tmp_path, timestamps)
        images = [
            ImagePart(
                label=f"Video frame at {format_timestamp(f.timestamp_seconds)} -- attachment: {attachment.filename}",
                data=f.image_bytes,
                mime_type="image/jpeg",
            )
            for f in frames
        ]
        entry = {
            "filename": attachment.filename,
            "kind": "video",
            "duration_seconds": duration,
            "video_frames_sampled": len(frames),
            "note": "frames only -- no audio transcript (speech-to-text not yet built)",
        }
        return entry, images
    finally:
        Path(tmp_path).unlink(missing_ok=True)
