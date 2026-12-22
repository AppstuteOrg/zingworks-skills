"""Fathom (fathom.video) call-recording extraction via the public share page.

Why not the official REST API (api.fathom.ai): it only sees recordings that
belong to the API key's own Fathom workspace. A link forwarded from someone
else's Fathom account (a different team/org) won't resolve, which is the
common case for links pasted into an email. Confirmed broken this way
against a real account on 2026-10-14.

Why scrape the share page instead: a share link is genuinely viewable with
no login (confirmed against Fathom's own public demo link and Fathom's help
docs), so whatever data it renders should be fetchable directly.

How this works (reverse-engineered against Fathom's own public demo link,
https://fathom.video/share/XzMiaQ5WEEhtY1ybir4YyWSgZyNxyqNZ, verified
2026-10-14): the page is a Laravel + Inertia.js SPA. Two plain HTTP GETs in
the same `requests.Session` (cookies matter) are enough -- no headless
browser, no API key:

1. GET the share URL normally. The HTML contains an initial Inertia
   `data-page` JSON blob with call metadata (id, title, video/audio URLs)
   but NOT the transcript or AI summary -- those are Inertia "deferred
   props", intentionally left unresolved on the first load.
2. GET the SAME URL again, same session, with Inertia's partial-reload
   headers (`X-Inertia`, `X-Inertia-Partial-Component`,
   `X-Inertia-Partial-Data`) explicitly asking for the deferred prop names.
   The server responds with a plain JSON body containing them.

This is inherently fragile: it depends on Fathom's current frontend
internals (Inertia prop names: `call`, `transcriptCues`, `aiNotes`), which
are not a public contract and can change without notice. The domain also
sits behind Cloudflare bot protection -- a bare request with unusual
headers and no prior page load got blocked during testing, which is why
step 1 always runs first, in the same session, before step 2.
"""

from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass

import requests

FATHOM_LINK_RE = re.compile(r"https?://(?:www\.)?fathom\.video/share/\S+")
HTML_TAG_RE = re.compile(r"<[^>]+>")
DATA_PAGE_RE = re.compile(r'data-page="([^"]+)"')

DEFERRED_PROPS = "call,transcriptCues,cueSpans,aiNotes,noteClips"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)


def find_fathom_links(text: str) -> list[str]:
    links = (m.rstrip(").,>\"'") for m in FATHOM_LINK_RE.findall(text))
    return sorted(set(links))


@dataclass
class FathomRecording:
    recording_id: int | None
    share_url: str
    title: str | None
    summary_markdown: str | None
    transcript_text: str | None
    video_url: str | None
    duration_seconds: float | None


def fetch_recording_for_link(link: str, timeout: float = 20.0) -> FathomRecording:
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    initial = session.get(link, timeout=timeout)
    initial.raise_for_status()
    match = DATA_PAGE_RE.search(initial.text)
    if not match:
        raise ValueError(
            f"No Inertia data-page payload found at {link} -- the link may be "
            "invalid/expired, or Fathom's page structure has changed (see the "
            "module docstring for how to re-diagnose this)."
        )
    page = json.loads(html.unescape(match.group(1)))

    headers = {
        "X-Inertia": "true",
        "X-Inertia-Partial-Component": page["component"],
        "X-Inertia-Partial-Data": DEFERRED_PROPS,
        "Accept": "text/html, application/xhtml+xml",
        "Referer": link,
    }
    if page.get("version"):
        headers["X-Inertia-Version"] = page["version"]

    deferred = session.get(link, headers=headers, timeout=timeout)
    deferred.raise_for_status()
    props = deferred.json().get("props", {})
    initial_props = page.get("props") or {}

    call = props.get("call") or initial_props.get("call") or {}
    return FathomRecording(
        recording_id=call.get("id"),
        share_url=link,
        title=call.get("title") or call.get("topic"),
        summary_markdown=_pick_summary((props.get("aiNotes") or {}).get("notes")),
        transcript_text=_flatten_transcript(props.get("transcriptCues")),
        video_url=call.get("video_url"),
        duration_seconds=initial_props.get("duration"),
    )


def _pick_summary(notes: list[dict] | None) -> str | None:
    if not notes:
        return None
    chosen = next(
        (n for n in notes if (n.get("aiTemplate") or {}).get("name") == "Enhanced"),
        notes[0],
    )
    text = chosen.get("noteText") or ""
    return HTML_TAG_RE.sub("", text).strip() or None


def _flatten_transcript(cues: list | None) -> str | None:
    if not cues:
        return None
    lines = []
    for group in cues:
        for turn in group:
            timestamp = _format_timestamp(turn.get("start_time", 0))
            speaker = turn.get("speaker_name") or "Unknown"
            text = turn.get("text", "")
            lines.append(f"[{timestamp}] {speaker}: {text}")
    return "\n".join(lines) if lines else None


def _format_timestamp(seconds: float) -> str:
    total = int(seconds)
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"
