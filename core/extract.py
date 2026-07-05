"""
Step 2 — Extract resume text.

Supports the two formats the assignment requires: PDF and DOCX.
Returns clean plain text ready to send to the AI.
Raises UnsupportedFormat for anything else so the pipeline can skip it gracefully.
"""
from pathlib import Path


class UnsupportedFormat(Exception):
    pass


SUPPORTED = {".pdf", ".docx"}


def is_supported(filename: str) -> bool:
    return Path(filename).suffix.lower() in SUPPORTED


def extract_text(path) -> str:
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".pdf":
        text = _from_pdf(path)
    elif ext == ".docx":
        text = _from_docx(path)
    else:
        raise UnsupportedFormat(f"Unsupported file type: {ext}")
    return _clean(text)


def _from_pdf(path) -> str:
    import pdfplumber
    parts = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            parts.append(page.extract_text() or "")
    return "\n".join(parts)


def _from_docx(path) -> str:
    import docx  # python-docx
    document = docx.Document(str(path))
    parts = [p.text for p in document.paragraphs]
    # Also pull text from tables (many resumes use tables for layout).
    for table in document.tables:
        for row in table.rows:
            parts.append(" ".join(cell.text for cell in row.cells))
    return "\n".join(parts)


def _clean(text: str) -> str:
    # Collapse excessive blank lines, strip trailing whitespace per line.
    lines = [ln.rstrip() for ln in text.splitlines()]
    cleaned, blank = [], 0
    for ln in lines:
        if ln.strip() == "":
            blank += 1
            if blank <= 1:
                cleaned.append("")
        else:
            blank = 0
            cleaned.append(ln)
    return "\n".join(cleaned).strip()
