# What changed in this revision

## Bugs fixed
- Skill matching: "machine learning" no longer matches the word "machine"; "Python." / C++ / C# / scikit-learn handled (services/skills.py)
- Ollama / parser errors were saved to the database as if they were results: now typed exceptions, flagged in the UI, never stored
- Duplicate screening rows on every click: one row per (candidate, job, user), enforced by a unique index; old duplicates merged on migration
- Resume uploads overwrote each other (same filename): random server-side names, size/type validation
- Login: Sign Up tab disappeared after a failed login; plaintext passwords; visible default admin/admin123; role never used
- PDF report relied on legacy `fpdf` 1.x behaviour: moved to fpdf2, generated on demand instead of every rerun
- CORS `*` with credentials and unauthenticated API: explicit origins, API key
- Config was duplicated in three places: single `config/settings.py`
- Dead code removed (old scoring.py, pdf_generator.py, file_handler.py, job_matching.py, resume_summary.py)

## Features added
1. Structured extraction (Pydantic, grounded)  2. Hybrid scoring with breakdown  3. Evaluation harness
4. Job-wise ranking, bulk screening, pipeline statuses  5. Anonymisation, injection defence, human review, audit log
6. bcrypt, .env, LLM client, pytest, Docker, GitHub Actions
