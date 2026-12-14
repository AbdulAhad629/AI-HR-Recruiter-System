import json
import sqlite3

import pytest

from config import settings
from database import models
from database.db import init_db


def test_screening_is_upserted_not_duplicated(seeded):
    job_id, cand_id = seeded
    for score in (40, 55, 70):
        models.upsert_screening_result(cand_id, job_id, "alice", score, "s", "a", breakdown={"x": 1})
    rows = models.get_screening_results("alice")
    assert len(rows) == 1 and rows[0]["match_score"] == 70


def test_user_isolation(seeded):
    job_id, cand_id = seeded
    assert models.get_jobs("mallory") == [] and models.get_candidates("mallory") == []
    assert models.get_job_by_id(job_id, "mallory") is None
    assert models.get_candidate_by_id(cand_id, "mallory") is None


def test_pipeline_flow_and_audit(seeded):
    job_id, cand_id = seeded
    models.ensure_application(cand_id, job_id, "alice")
    models.ensure_application(cand_id, job_id, "alice")           # idempotent
    assert models.get_application(cand_id, job_id, "alice")["status"] == "New"

    models.mark_screened(cand_id, job_id, "alice")
    assert models.get_application(cand_id, job_id, "alice")["status"] == "Screened"

    models.set_application_status(cand_id, job_id, "alice", "Shortlisted", "great fit")
    models.mark_screened(cand_id, job_id, "alice")                # AI re-run must not undo the human
    assert models.get_application(cand_id, job_id, "alice")["status"] == "Shortlisted"

    event = [e for e in models.get_audit_log("alice") if e["action"] == "status_changed"][0]
    details = json.loads(event["details"])
    assert details["from"] == "Screened" and details["to"] == "Shortlisted" and details["note"] == "great fit"

    with pytest.raises(ValueError):
        models.set_application_status(cand_id, job_id, "alice", "Hired!!")


def test_pipeline_is_ranked_best_first(seeded):
    job_id, cand_id = seeded
    other = models.add_candidate("Zed", "z@x.com", "", "", "text", "alice")
    for cid, score in ((cand_id, 55), (other, 80)):
        models.ensure_application(cid, job_id, "alice")
        models.upsert_screening_result(cid, job_id, "alice", score, "", "")
    assert [p["match_score"] for p in models.get_pipeline_for_job(job_id, "alice")] == [80, 55]


def test_cascade_delete(seeded):
    job_id, cand_id = seeded
    models.ensure_application(cand_id, job_id, "alice")
    models.upsert_screening_result(cand_id, job_id, "alice", 50, "", "")
    models.delete_candidate(cand_id, "alice")
    assert models.get_screening_results("alice") == []
    assert models.get_pipeline_for_job(job_id, "alice") == []


def test_migration_from_old_schema_dedupes_and_keeps_data(tmp_path, monkeypatch):
    old_db = tmp_path / "old.db"
    conn = sqlite3.connect(old_db)
    conn.executescript("""
        CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE, password TEXT, role TEXT);
        CREATE TABLE jobs (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, department TEXT, description TEXT,
                           required_skills TEXT, experience_required TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE candidates (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, email TEXT, phone TEXT,
                           resume_path TEXT, resume_text TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE screening_results (id INTEGER PRIMARY KEY AUTOINCREMENT, candidate_id INTEGER, job_id INTEGER,
                           match_score INTEGER, ai_summary TEXT, ai_match_analysis TEXT,
                           created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE interviews (id INTEGER PRIMARY KEY AUTOINCREMENT, candidate_id INTEGER, job_id INTEGER,
                           questions TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        INSERT INTO jobs (title) VALUES ('Old job');
        INSERT INTO candidates (name) VALUES ('Old cand');
        INSERT INTO screening_results (candidate_id, job_id, match_score) VALUES (1,1,10),(1,1,20),(1,1,30);
    """)
    conn.commit()
    conn.close()

    monkeypatch.setattr(settings, "DATABASE_PATH", old_db)
    init_db()
    init_db()  # twice: must be idempotent
    assert [j["title"] for j in models.get_jobs("admin")] == ["Old job"]
    rows = models.get_screening_results("admin")
    assert len(rows) == 1 and rows[0]["match_score"] == 30        # newest duplicate kept
