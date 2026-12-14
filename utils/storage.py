"""Safe resume storage: unique server-generated names, size and type checks."""
import re
import uuid
from pathlib import Path

from config import settings
from utils.resume_parser import SUPPORTED_EXTENSIONS, ResumeParseError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
PHONE_RE = re.compile(r"^[+()\-\s\d]{7,20}$")


def is_valid_email(email: str) -> bool:
    return bool(EMAIL_RE.match((email or "").strip()))


def is_valid_phone(phone: str) -> bool:
    """Phone is optional; if given it must look like a phone number."""
    return not phone or bool(PHONE_RE.match(phone.strip()))


def save_uploaded_file(uploaded_file) -> str:
    """Persist a Streamlit UploadedFile under a random name (no overwrites, no user-controlled path)."""
    extension = Path(uploaded_file.name).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise ResumeParseError(f"Unsupported file type '{extension}'. Use PDF, DOCX or TXT.")

    data = uploaded_file.getbuffer()
    if len(data) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise ResumeParseError(f"File is larger than {settings.MAX_UPLOAD_MB} MB.")

    folder = Path(settings.UPLOAD_FOLDER)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{uuid.uuid4().hex}{extension}"
    path.write_bytes(bytes(data))
    return str(path)
