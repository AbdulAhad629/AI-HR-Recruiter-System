"""Central configuration. Every value can be overridden with an environment
variable or a `.env` file in the project root (see `.env.example`)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


# ---- LLM (Ollama) ----
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "phi3:latest")
LLM_TIMEOUT = _int("LLM_TIMEOUT", 120)
LLM_RETRIES = _int("LLM_RETRIES", 2)
LLM_NUM_CTX = _int("LLM_NUM_CTX", 4096)
LLM_NUM_PREDICT = _int("LLM_NUM_PREDICT", 512)
# Set USE_LLM=false to run fully offline (heuristic extraction + templated explanation).
USE_LLM = _bool("USE_LLM", True)

# ---- Embeddings ----
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
# auto = sentence-transformers if installed/downloadable, else TF-IDF fallback
EMBEDDING_BACKEND = os.getenv("EMBEDDING_BACKEND", "auto")  # auto | sbert | tfidf

# ---- Storage ----
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", BASE_DIR / "data" / "hr_system.db"))
UPLOAD_FOLDER = Path(os.getenv("UPLOAD_FOLDER", BASE_DIR / "data" / "resumes"))
MAX_UPLOAD_MB = _int("MAX_UPLOAD_MB", 5)

# ---- Auth ----
ALLOW_SIGNUP = _bool("ALLOW_SIGNUP", True)
MAX_FAILED_LOGINS = _int("MAX_FAILED_LOGINS", 5)
LOGIN_LOCKOUT_MINUTES = _int("LOGIN_LOCKOUT_MINUTES", 5)
MIN_PASSWORD_LENGTH = _int("MIN_PASSWORD_LENGTH", 8)

# ---- Scoring ----
# Weights must sum to 100. Fixed a-priori (NOT tuned on the evaluation set).
SCORE_WEIGHTS = {
    "must_have_skills": 35,
    "nice_to_have_skills": 10,
    "semantic_similarity": 25,
    "experience": 20,
    "education": 10,
}
# With the TF-IDF fallback the semantic component is down-weighted (see services/scoring.py).
TFIDF_SEMANTIC_WEIGHT = _int("TFIDF_SEMANTIC_WEIGHT", 10)
SHORTLIST_THRESHOLD = _int("SHORTLIST_THRESHOLD", 60)
HOLD_THRESHOLD = _int("HOLD_THRESHOLD", 40)

# ---- Backend API ----
API_KEY = os.getenv("API_KEY", "")
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:8501").split(",") if o.strip()]
