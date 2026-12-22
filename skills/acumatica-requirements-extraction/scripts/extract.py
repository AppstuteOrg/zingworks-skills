"""CLI wrapper around the fetch/parse extraction library, for Claude to run
via Bash as part of the acumatica-requirements-extraction skill.

Why a CLI instead of an MCP server: this skill's library code
(src/bundler.py, src/email_source, src/extractors) has zero dependency on
the `mcp` package -- it was already written decoupled from any particular
calling convention. A CLI is the simplest way to expose it: no server
process to keep alive, no protocol registration, just "run this script,
read its output." Shipping the skill is then just copying this folder.

No LLM call happens anywhere in this script or the library it wraps --
requirement synthesis is Claude's job, done after reading this script's
output (see SKILL.md).

Usage:
    python extract.py search --subjects "requirement,Acumatica" [--senders "a@b.com,c@d.com"]
    python extract.py fetch --message-id "<...>" --out-dir ./out
    python extract.py fathom --url "https://fathom.video/share/..." --out-dir ./out
"""

from __future__ import annotations

import argparse
import importlib
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# Every with-skill eval run during testing hit a missing-dependency error
# mid-task rather than running `pip install -r requirements.txt` first (an
# easy prerequisite step to skip when jumping straight to using the tool).
# Checking and self-installing here means that step can't be missed.
_REQUIRED_MODULES = ["dotenv", "requests", "bs4", "pdfplumber", "docx", "pptx", "imageio_ffmpeg"]


def _ensure_dependencies() -> None:
    missing = []
    for mod in _REQUIRED_MODULES:
        try:
            importlib.import_module(mod)
        except ImportError:
            missing.append(mod)
    if missing:
        print(f"Installing missing dependencies ({', '.join(missing)})...", file=sys.stderr)
        subprocess.run(
            [
                sys.executable, "-m", "pip", "install", "--quiet",
                "-r", str(Path(__file__).resolve().parent / "requirements.txt"),
            ],
            check=True,
        )


_ensure_dependencies()

from src import config  # noqa: E402
from src.bundler import build_bundle, fetch_fathom_link  # noqa: E402
from src.email_source.imap_source import ImapEmailSource  # noqa: E402


def _email_source() -> ImapEmailSource:
    return ImapEmailSource(
        host=config.require(config.IMAP_HOST, "IMAP_HOST"),
        user=config.require(config.IMAP_USER, "IMAP_USER"),
        app_password=config.require(config.IMAP_APP_PASSWORD, "IMAP_APP_PASSWORD"),
        mailbox=config.IMAP_MAILBOX,
    )


def cmd_search(args: argparse.Namespace) -> None:
    subjects = [s.strip() for s in args.subjects.split(",") if s.strip()]
    senders = [s.strip() for s in args.senders.split(",") if s.strip()] if args.senders else None
    summaries = _email_source().search(subjects, senders)
    print(
        json.dumps(
            [
                {
                    "message_id": s.message_id,
                    "subject": s.subject,
                    "sender": s.sender,
                    "date": str(s.date) if s.date else None,
                }
                for s in summaries
            ],
            indent=2,
        )
    )


def _write_images(images, out_dir: Path) -> list[dict]:
    images_dir = out_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    manifest = []
    for i, image in enumerate(images, start=1):
        slug = re.sub(r"[^a-zA-Z0-9]+", "_", image.label).strip("_")[:60]
        ext = "jpg" if "jpeg" in image.mime_type else image.mime_type.split("/")[-1]
        filename = f"{i:02d}_{slug}.{ext}"
        (images_dir / filename).write_bytes(image.data)
        manifest.append({"file": f"images/{filename}", "label": image.label})
    return manifest


def _finish(out_dir: Path, bundle_summary: dict, manifest: list[dict]) -> None:
    (out_dir / "bundle.json").write_text(json.dumps(bundle_summary, indent=2), encoding="utf-8")
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Wrote {out_dir / 'bundle.json'}")
    print(f"Wrote {len(manifest)} image(s) under {out_dir / 'images'}/ -- see {out_dir / 'manifest.json'} for labels.")
    print("Read bundle.json for text content, and Read each image file listed in manifest.json to view it.")


def cmd_fetch(args: argparse.Namespace) -> None:
    """Full IMAP-based fetch: body + attachments + any Fathom links found in
    the body. Needed only when an email has a genuine document attachment
    (PDF/DOCX/PPTX/etc) to extract -- Gmail MCP's own get_message already
    gives the body text and attachment filenames/mimeTypes with no IMAP at
    all, but not the attachment bytes themselves (confirmed empirically:
    its response carries filename/mimeType/an opaque id, no content, and
    there's no companion tool to resolve that id into bytes). If an email's
    attachments are just inline signature images (check the mimeType you
    already have from Gmail MCP), skip this and use `fathom` below instead
    -- no IMAP credentials needed for that path at all."""
    message = _email_source().fetch_by_message_id(args.message_id)
    if message is None:
        print(json.dumps({"error": f"No email found with Message-ID {args.message_id!r}"}))
        sys.exit(1)

    bundle = build_bundle(message)
    out_dir = Path(args.out_dir)
    manifest = _write_images(bundle.images, out_dir)
    _finish(
        out_dir,
        {
            "email": bundle.email,
            "attachments": bundle.attachments,
            "fathom_recordings": bundle.fathom_recordings,
            "warnings": bundle.warnings,
        },
        manifest,
    )


def cmd_fathom(args: argparse.Namespace) -> None:
    """Fathom-only fetch, no email/IMAP involved at all. Use this when
    you've already read the email body yourself (e.g. via Gmail MCP) and
    just need the Fathom link it contains resolved -- the common case,
    since most emails with a Fathom link don't have a separate substantive
    attachment."""
    recording_entry, images, warning = fetch_fathom_link(args.url)
    out_dir = Path(args.out_dir)
    if warning:
        print(json.dumps({"error": warning}))
        sys.exit(1)
    manifest = _write_images(images, out_dir)
    _finish(out_dir, {"fathom_recordings": [recording_entry], "warnings": []}, manifest)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    subparsers = parser.add_subparsers(dest="command", required=True)

    search_parser = subparsers.add_parser("search", help="Search the mailbox directly (manual/fallback use)")
    search_parser.add_argument("--subjects", required=True, help="Comma-separated subject keywords (any match)")
    search_parser.add_argument("--senders", help="Comma-separated sender emails (any match, optional)")
    search_parser.set_defaults(func=cmd_search)

    fetch_parser = subparsers.add_parser("fetch", help="Full IMAP fetch (body + attachments + Fathom) by Message-ID")
    fetch_parser.add_argument("--message-id", required=True, help="RFC822 Message-ID, e.g. <abc@mail.gmail.com>")
    fetch_parser.add_argument("--out-dir", required=True, help="Directory to write bundle.json, manifest.json, images/")
    fetch_parser.set_defaults(func=cmd_fetch)

    fathom_parser = subparsers.add_parser("fathom", help="Fathom-only fetch, no email/IMAP involved")
    fathom_parser.add_argument("--url", required=True, help="A fathom.video/share/... link")
    fathom_parser.add_argument("--out-dir", required=True, help="Directory to write bundle.json, manifest.json, images/")
    fathom_parser.set_defaults(func=cmd_fathom)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
