from pathlib import Path

import docx2txt
import pdfplumber

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}
MIN_TEXT_CHARS = 80  # below this a PDF is almost certainly a scan / image-only file


class ResumeParseError(ValueError):
    """The file could not be turned into usable text. The message is user-facing."""


def extract_resume_text(file_path) -> str:
    """Extract text from PDF/DOCX/TXT. Raises ResumeParseError instead of returning
    an error string (which used to be stored in the database as if it were the resume)."""
    path = Path(file_path)
    extension = path.suffix.lower()

    if extension == ".pdf":
        text = extract_text_from_pdf(path)
    elif extension == ".docx":
        text = extract_text_from_docx(path)
    elif extension == ".txt":
        text = extract_text_from_txt(path)
    else:
        raise ResumeParseError(f"Unsupported file type '{extension}'. Use PDF, DOCX or TXT.")

    text = text.strip()
    if len(text) < MIN_TEXT_CHARS:
        raise ResumeParseError(
            "Almost no text could be extracted. If this is a scanned/image PDF, "
            "please upload a text-based PDF, a DOCX, or paste the text into a TXT file."
        )
    return text


def extract_text_from_pdf(file_path) -> str:
    parts = []
    try:
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    parts.append(page_text)
    except Exception as exc:
        raise ResumeParseError(f"Could not read PDF: {exc}") from exc
    return "\n".join(parts)


def extract_text_from_docx(file_path) -> str:
    try:
        return docx2txt.process(str(file_path)) or ""
    except Exception as exc:
        raise ResumeParseError(f"Could not read DOCX: {exc}") from exc


def extract_text_from_txt(file_path) -> str:
    try:
        return Path(file_path).read_text(encoding="utf-8", errors="ignore")
    except Exception as exc:
        raise ResumeParseError(f"Could not read TXT: {exc}") from exc
