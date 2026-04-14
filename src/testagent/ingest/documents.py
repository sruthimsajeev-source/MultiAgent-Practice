"""Parse requirement documents (text, PDF, Word) into plain UTF-8 text."""

from __future__ import annotations

from pathlib import Path


def parse_requirement_document(filename: str, data: bytes) -> str:
    """
    Extract readable text from uploaded bytes. Filename extension selects parser.
    """
    ext = Path(filename).suffix.lower()
    if ext in (".txt", ".md", ".csv"):
        return data.decode("utf-8", errors="replace")
    if ext == ".pdf":
        return _pdf_text(data)
    if ext in (".docx", ".doc"):
        if ext == ".doc":
            raise ValueError(
                "Legacy .doc is not supported. Save as .docx or export to PDF/text and upload again."
            )
        return _docx_text(data)
    raise ValueError(f"Unsupported file type: {ext}. Use .txt, .md, .pdf, or .docx")


def _pdf_text(data: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as e:
        raise RuntimeError("PDF support requires the pypdf package") from e
    import io

    reader = PdfReader(io.BytesIO(data))
    parts: list[str] = []
    for page in reader.pages:
        t = page.extract_text() or ""
        if t.strip():
            parts.append(t)
    return "\n\n".join(parts).strip() or "(no text extracted from PDF)"


def _docx_text(data: bytes) -> str:
    try:
        from docx import Document
    except ImportError as e:
        raise RuntimeError("Word support requires the python-docx package") from e
    import io

    doc = Document(io.BytesIO(data))
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip()).strip() or "(empty document)"
