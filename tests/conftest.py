import os

# Must be set before `config.settings` is imported anywhere.
os.environ.setdefault("USE_LLM", "false")
os.environ.setdefault("EMBEDDING_BACKEND", "tfidf")

import pytest  # noqa: E402

from config import settings  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    """Every test gets its own database/upload folder and no LLM."""
    monkeypatch.setattr(settings, "DATABASE_PATH", tmp_path / "test.db")
    monkeypatch.setattr(settings, "UPLOAD_FOLDER", tmp_path / "resumes")
    monkeypatch.setattr(settings, "USE_LLM", False)
    from database.db import init_db
    init_db()
    yield


@pytest.fixture
def seeded():
    """One user with one job and one candidate."""
    from database import models
    job_id = models.add_job("ML Engineer", "AI", "Build NLP models", "Python, machine learning, Docker",
                            "2+ years", "alice", nice_to_have_skills="AWS", min_education="Bachelor")
    cand_id = models.add_candidate(
        "Sara Ali", "sara@example.com", "", "",
        "Sara Ali\nML Engineer, Jan 2021 - Present. Built NLP models in Python and PyTorch, deployed with Docker on AWS.\n"
        "BS Computer Science, University of X. She enjoys research.", "alice")
    return job_id, cand_id
