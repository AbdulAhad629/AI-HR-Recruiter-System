# IntelliHire - AI HR Recruiter System

Explainable resume screening for recruiters. A **local** LLM (Ollama) reads resumes, a **deterministic hybrid scorer**
ranks them, and **a human always makes the final decision**. Built with Streamlit, SQLite, Pydantic and scikit-learn.

> Author: Abdul Ahad

## What it does

| Area | Details |
|---|---|
| Structured extraction | LLM returns JSON (skills, years, education, projects, titles), validated with Pydantic, **grounded** in the resume text (hallucinated skills are dropped), with an offline heuristic fallback |
| Hybrid scoring | must-have skills 35 + nice-to-have 10 + semantic similarity 25 + experience 20 + education 10; skill synonyms (ML = machine learning); every component is shown in the UI |
| Ranking & pipeline | Rank all candidates per job, bulk-screen, statuses New / Screened / Shortlisted / Hold / Rejected. **Only a recruiter can Shortlist/Hold/Reject** |
| Responsible AI | Resumes are anonymised before screening (name, contact, gender words, age, nationality...), prompt-injection text is redacted and flagged, the LLM never sees raw resume text when writing explanations and cannot change the score, "human review required" everywhere |
| Audit log | Logins, screenings, uploads, exports and every human decision (with previous status and note) |
| Evaluation | `python -m evaluation.run_eval` compares the original keyword scorer with the hybrid scorer (see results below) |
| Engineering | bcrypt passwords + lockout, env config, LLM client with retry/timeout/typed errors, safe uploads, SQLite migrations, tests, Docker, CI |

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt            # add requirements-embeddings.txt for dense embeddings
cp .env.example .env                       # optional
ollama pull phi3:latest && ollama serve    # optional: the app also runs without the LLM
streamlit run app.py
```

On first start there are **no default credentials**: the app asks you to create the first admin account
(or set `ADMIN_USERNAME` / `ADMIN_PASSWORD`). Databases from the old version are migrated automatically:
plaintext passwords are hashed and duplicate screening rows are merged.

### Docker

```bash
docker compose up --build        # app on :8501, Ollama on :11434, phi3 pulled automatically
```

### Offline / no LLM

`USE_LLM=false` (or untick "Use local LLM" in the UI) runs everything with heuristic extraction and a rule-based
explanation. If Ollama is down, the app degrades the same way and tells the user, instead of saving an error message.

## How scoring works

```
score = sum(weight_i * ratio_i) / sum(applicable weights) * 100
```

Components that do not apply to a job (e.g. no nice-to-have list) are dropped and the remaining weights renormalised.
Suggestion: `>= 60` Shortlist, `>= 40` Hold, else Reject. Two guards: a high score cannot be a Shortlist if fewer than half of
the must-have skills are present or if there is no experience evidence at all (typical keyword stuffing).
Thresholds and weights are in `config/settings.py`.

Semantic similarity uses `sentence-transformers` when installed and downloadable, otherwise TF-IDF. TF-IDF is only
lexical overlap and rewards keyword stuffing, so its weight is reduced from 25 to 10 (`TFIDF_SEMANTIC_WEIGHT`).

## Evaluation (what is and is not proven)

40 synthetic resumes, 5 jobs, graded 0-3 by the author (positive = grade >= 2). TF-IDF backend, heuristic extraction.

| Scorer | Spearman | NDCG | AUC | Best F1 |
|---|---|---|---|---|
| Keyword baseline (original) | 0.54 | 0.87 | 0.77 | 0.77 |
| Hybrid | 0.69 | 0.90 | 0.82 | 0.76 |

AUC difference +0.05 with a bootstrap 95% CI of -0.10 to +0.21: **the improvement is suggestive, not statistically
established**, and F1 is not better. Full tables, ablations and a held-out check: `evaluation/RESULTS.md`.
The dataset is synthetic and author-labelled; replace `evaluation/dataset.json` with real, consented, anonymised resumes
labelled by several recruiters before drawing conclusions. Thresholds were calibrated for the TF-IDF backend and should be
re-calibrated if you switch to dense embeddings.

## Project layout

```
app.py                 Streamlit entry point
auth/                  bcrypt hashing, lockout, login UI
config/settings.py     all configuration (env / .env)
database/              schema + migrations (db.py), data access (models.py)
genai/                 llm_client (retry, typed errors), extraction (Pydantic), interview, safety
services/              skills, experience, anonymizer, embeddings, scoring, screening_service
modules/               Streamlit pages (ranking, screening, audit, evaluation, ...)
backend/main.py        optional FastAPI with API-key auth, no wildcard CORS
evaluation/            labelled set + run_eval.py + results
tests/                 pytest suite
```

## Development

```bash
pip install -r requirements-dev.txt
ruff check . && pytest
python -m evaluation.run_eval
uvicorn backend.main:app      # needs API_KEY in .env
```

## Known limitations

- Heuristic experience/education extraction is regex-based; unusual formats are missed.
- Core PDF fonts are latin-1: non-Latin characters in the PDF report become `?` (the CSV is UTF-8).
- Anonymisation is regex-based and conservative, not a guarantee. Keep a human in the loop.
- Scanned (image-only) PDFs are rejected with a clear message; there is no OCR.
- Tables created by old versions cannot get new foreign keys via SQLite migrations; fresh databases have them.
