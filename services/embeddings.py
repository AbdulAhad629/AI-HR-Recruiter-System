"""Semantic similarity with graceful degradation.

Order of preference (EMBEDDING_BACKEND=auto):
  1. sentence-transformers (dense embeddings, best quality)
  2. TF-IDF cosine (scikit-learn; fully offline, no model download)

`similarity()` always returns a value in [0, 1] that is already rescaled per
backend, so the scorer does not care which one is active.
"""
import logging
import re
from functools import lru_cache

import numpy as np

from config import settings

logger = logging.getLogger(__name__)


def _clip01(x: float) -> float:
    return float(min(1.0, max(0.0, x)))


class TfidfBackend:
    name = "tfidf"
    # cosine on short docs is rarely above ~0.5 even for a very good match
    LOW, HIGH = 0.02, 0.45

    def similarity(self, a: str, b: str) -> float:
        from sklearn.feature_extraction.text import TfidfVectorizer

        if not a.strip() or not b.strip():
            return 0.0
        vec = TfidfVectorizer(
            lowercase=True, sublinear_tf=True, stop_words="english",
            token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z0-9+#.\-]{1,}\b", ngram_range=(1, 2),
        )
        try:
            m = vec.fit_transform([a, b])
        except ValueError:  # empty vocabulary
            return 0.0
        cos = float((m[0].multiply(m[1])).sum())  # rows are L2-normalised
        return _clip01((cos - self.LOW) / (self.HIGH - self.LOW))


class SbertBackend:
    name = "sbert"
    # MiniLM cosine for related-but-not-identical texts typically sits in 0.15-0.65
    LOW, HIGH = 0.15, 0.65

    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer  # heavy import, keep lazy

        self.model = SentenceTransformer(model_name)

    def similarity(self, a: str, b: str) -> float:
        if not a.strip() or not b.strip():
            return 0.0
        va, vb = self.model.encode([a[:4000], b[:4000]], normalize_embeddings=True)
        return _clip01((float(np.dot(va, vb)) - self.LOW) / (self.HIGH - self.LOW))


@lru_cache(maxsize=1)
def get_backend():
    choice = settings.EMBEDDING_BACKEND.lower()
    if choice in ("auto", "sbert"):
        try:
            backend = SbertBackend(settings.EMBEDDING_MODEL)
            logger.info("Embedding backend: sentence-transformers (%s)", settings.EMBEDDING_MODEL)
            return backend
        except Exception as exc:  # not installed, offline, model missing...
            if choice == "sbert":
                raise
            logger.warning("sentence-transformers unavailable (%s); using TF-IDF fallback.", exc)
    return TfidfBackend()


def similarity(a: str, b: str) -> float:
    return get_backend().similarity(a or "", b or "")


def backend_name() -> str:
    return get_backend().name


def clean_for_embedding(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()
