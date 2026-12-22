from __future__ import annotations

import io

from ..models import Attachment


def extract_text(attachment: Attachment) -> str | None:
    """Best-effort text extraction for a document attachment. Returns None
    for types we don't handle (images are sent straight to the vision LLM
    instead, see pipeline.py)."""
    name = attachment.filename.lower()
    try:
        if name.endswith(".pdf"):
            return _extract_pdf(attachment.data)
        if name.endswith(".docx"):
            return _extract_docx(attachment.data)
        if name.endswith(".pptx"):
            return _extract_pptx(attachment.data)
        if name.endswith((".txt", ".md", ".csv")):
            return attachment.data.decode("utf-8", errors="replace")
    except Exception as exc:  # noqa: BLE001 - surface the failure, don't crash the run
        return f"[Could not extract text from {attachment.filename}: {exc}]"
    return None


def _extract_pdf(data: bytes) -> str:
    import pdfplumber

    text_parts = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            text_parts.append(page.extract_text() or "")
    return "\n".join(text_parts)


def _extract_docx(data: bytes) -> str:
    import docx

    document = docx.Document(io.BytesIO(data))
    return "\n".join(p.text for p in document.paragraphs)


def _extract_pptx(data: bytes) -> str:
    from pptx import Presentation

    prs = Presentation(io.BytesIO(data))
    lines = []
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                lines.append(shape.text_frame.text)  # type: ignore[attr-defined]
    return "\n".join(lines)
