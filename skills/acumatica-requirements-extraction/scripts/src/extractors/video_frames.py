"""Samples still frames from a video source -- a Fathom call recording's
HLS stream, or (since 2026-10-19) a video file attached directly to an
email, same code either way.

Why: the transcript alone misses anything conveyed visually -- a participant
sharing their screen and pointing at something, or answering a question by
just showing it rather than describing it out loud. That's a real gap found
in testing: a screen-share answered a question and the transcript-only
pipeline misread the requirement as a result. Sampling frames and handing
them to the vision-capable LLM alongside the transcript lets it catch that.

Verified against Fathom's public demo recording on 2026-10-14: ffmpeg (via
the `imageio-ffmpeg` bundled binary -- no system install, no API key) can
grab a frame directly from the `video_url` (.m3u8 HLS stream) Fathom's share
page returns. `extract_frames` takes whatever ffmpeg's `-i` accepts, so the
exact same function works on a local file path -- a raw video attachment
written to a temp file -- with no changes.

Known gap (logged 2026-10-19, not built): this is frames only, no audio
transcript. A video attachment with no Fathom link gets its visual content
but not what was said -- speech-to-text (e.g. open-source Whisper) would be
needed to close that, deferred as a separate, heavier addition until there's
a concrete case for it.

This is a blunt first pass: fixed-interval sampling across the whole
video/call, not smart detection of "this is probably a screen-share
moment". It's enough to close the specific gap found in testing; a sharper
version could instead target moments flagged by cue words in the transcript
("like this", "see here", "this button") or real scene-change detection --
noted as follow-up work, not built here.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass


@dataclass
class VideoFrame:
    timestamp_seconds: float
    image_bytes: bytes


def sample_timestamps(
    duration_seconds: float, max_frames: int, min_interval_seconds: float
) -> list[float]:
    """Evenly-spaced timestamps covering the call, never closer together
    than `min_interval_seconds`, capped at `max_frames` total (both to bound
    LLM cost/context size and keep extraction time reasonable -- each frame
    is a separate ffmpeg seek+fetch)."""
    if duration_seconds <= 0 or max_frames <= 0:
        return []
    interval = max(min_interval_seconds, duration_seconds / max_frames)
    timestamps = []
    t = 0.0
    while t < duration_seconds:
        timestamps.append(round(t, 1))
        t += interval
    return timestamps


def extract_frames(
    video_url: str, timestamps: list[float], timeout: float = 25.0
) -> list[VideoFrame]:
    """Grabs one JPEG frame per timestamp via ffmpeg. A timestamp that fails
    to extract is skipped, not raised -- one bad seek shouldn't blow up
    frame sampling for the rest of the call."""
    import imageio_ffmpeg

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    frames: list[VideoFrame] = []

    for ts in timestamps:
        cmd = [
            ffmpeg_exe,
            "-y",
            "-ss", str(ts),
            "-i", video_url,
            "-frames:v", "1",
            "-update", "1",
            "-q:v", "3",
            "-f", "image2pipe",
            "-vcodec", "mjpeg",
            "pipe:1",
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, timeout=timeout)
        except Exception:
            continue
        if result.returncode == 0 and result.stdout.startswith(b"\xff\xd8\xff"):
            frames.append(VideoFrame(timestamp_seconds=ts, image_bytes=result.stdout))

    return frames


def probe_duration_seconds(path: str, timeout: float = 20.0) -> float | None:
    """Reads a local video file's duration from ffmpeg's own container-
    metadata output. Deliberately not `imageio_ffmpeg.count_frames_and_secs`
    -- that does a full decode pass to count exact frames and its own docs
    warn it "can be quite slow for large files"; we only need an approximate
    duration to pick sample timestamps, so a metadata-only read is enough
    and stays fast regardless of video length. Returns None if ffmpeg's
    output doesn't contain a parseable Duration line (e.g. a corrupt file)."""
    import imageio_ffmpeg

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    try:
        # No output given, so ffmpeg prints container info to stderr and
        # exits non-zero -- expected, we only want the Duration line.
        result = subprocess.run(
            [ffmpeg_exe, "-i", path], capture_output=True, timeout=timeout, text=True
        )
    except Exception:
        return None

    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", result.stderr)
    if not match:
        return None
    hours, minutes, seconds = match.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def format_timestamp(seconds: float) -> str:
    total = int(seconds)
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"
