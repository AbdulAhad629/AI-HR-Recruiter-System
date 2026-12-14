"""Optional REST API over the same scoring engine as the Streamlit app.

    uvicorn backend.main:app --reload
    curl -H "X-API-Key: $API_KEY" -F resume=@cv.pdf -F "required_skills=Python, SQL" \
         -F "job_title=Data Analyst" -F "job_description=..." localhost:8000/analyze
"""
import hmac
import tempfile
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from genai.extraction import extract_resume_profile
from genai.llm_client import get_client
from services.anonymizer import anonymize
from services.scoring import JobSpec, hybrid_score
from utils.resume_parser import SUPPORTED_EXTENSIONS, ResumeParseError, extract_resume_text

app = FastAPI(title="IntelliHire API")

# Explicit origins only. A wildcard origin must never be combined with credentials.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["X-API-Key"],
)


def require_api_key(x_api_key: str = Header(default="")):
    if not settings.API_KEY:
        raise HTTPException(503, "Server has no API_KEY configured.")
    if not hmac.compare_digest(x_api_key, settings.API_KEY):
        raise HTTPException(401, "Invalid API key.")


@app.get("/health")
def health():
    return {"status": "ok", "llm_available": get_client().is_available(), "model": settings.OLLAMA_MODEL}


@app.post("/analyze", dependencies=[Depends(require_api_key)])
async def analyze(
    job_title: str = Form(...),
    job_description: str = Form(""),
    required_skills: str = Form(...),
    nice_to_have_skills: str = Form(""),
    experience_required: str = Form(""),
    min_education: str = Form("Any"),
    use_llm: bool = Form(False),
    resume: UploadFile = File(...),
):
    suffix = Path(resume.filename or "").suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise HTTPException(400, "Only PDF, DOCX or TXT resumes are supported.")

    data = await resume.read()
    if len(data) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File larger than {settings.MAX_UPLOAD_MB} MB.")

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"resume{suffix}"
        path.write_bytes(data)
        try:
            text = extract_resume_text(path)
        except ResumeParseError as exc:
            raise HTTPException(400, str(exc)) from exc

    anonymized, redactions = anonymize(text)
    profile = extract_resume_profile(anonymized, use_llm=use_llm)
    job = JobSpec(job_title, job_description, required_skills, nice_to_have_skills,
                  experience_required, min_education)
    result = hybrid_score(anonymized, profile, job)

    return {
        "score": result.total,
        "ai_suggestion": result.decision,
        "human_review_required": True,
        "breakdown": result.components,
        "matched_required": result.matched_must,
        "missing_required": result.missing_must,
        "extraction_source": profile.source,
        "flags": profile.flags,
        "redactions": redactions,
    }
