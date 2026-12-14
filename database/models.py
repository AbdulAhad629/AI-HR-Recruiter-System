"""Data-access layer. Every query is scoped to `hr_username` (multi-user isolation)."""
import json

from database.db import get_connection

STATUSES = ["New", "Screened", "Shortlisted", "Hold", "Rejected"]
HR_DECISION_STATUSES = ["Shortlisted", "Hold", "Rejected"]  # only a human may set these


# ---------------- AUDIT ----------------

def log_event(hr_username, action, entity_type=None, entity_id=None, details=None):
    if details is not None and not isinstance(details, str):
        details = json.dumps(details, default=str)
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO audit_log (hr_username, action, entity_type, entity_id, details) VALUES (?,?,?,?,?)",
            (hr_username, action, entity_type, entity_id, details),
        )


def get_audit_log(hr_username=None, action=None, limit=500):
    """hr_username=None returns every user's events (admin view)."""
    query, params = "SELECT * FROM audit_log WHERE 1=1", []
    if hr_username:
        query += " AND hr_username = ?"
        params.append(hr_username)
    if action:
        query += " AND action = ?"
        params.append(action)
    query += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    with get_connection() as conn:
        return conn.execute(query, params).fetchall()


def count_recent_failed_logins(username, minutes):
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) AS n FROM audit_log
            WHERE action = 'login_failed' AND hr_username = ?
              AND created_at >= datetime('now', ?)
              AND id > COALESCE((SELECT MAX(id) FROM audit_log
                                 WHERE action = 'login_success' AND hr_username = ?), 0)
            """,
            (username, f"-{int(minutes)} minutes", username),
        ).fetchone()
    return row["n"]


# ---------------- USERS ----------------

def count_users():
    with get_connection() as conn:
        return conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]


def get_user(username):
    with get_connection() as conn:
        return conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()


def create_user(username, password_hash, role="HR"):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO users (username, password, role) VALUES (?,?,?)",
            (username, password_hash, role),
        )


def update_user_password(username, password_hash):
    with get_connection() as conn:
        conn.execute("UPDATE users SET password = ? WHERE username = ?", (password_hash, username))


def get_all_users():
    with get_connection() as conn:
        return conn.execute("SELECT id, username, role FROM users").fetchall()


def get_all_users_with_passwords():
    with get_connection() as conn:
        return conn.execute("SELECT id, username, password, role FROM users").fetchall()


# ---------------- JOBS ----------------

def add_job(title, department, description, required_skills, experience_required,
            hr_username, nice_to_have_skills="", min_education="Any"):
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO jobs (title, department, description, required_skills,
                              nice_to_have_skills, experience_required, min_education, hr_username)
            VALUES (?,?,?,?,?,?,?,?)
            """,
            (title, department, description, required_skills, nice_to_have_skills,
             experience_required, min_education, hr_username),
        )
        return cur.lastrowid


def get_jobs(hr_username):
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM jobs WHERE hr_username = ? ORDER BY id DESC", (hr_username,)
        ).fetchall()


def get_job_by_id(job_id, hr_username):
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM jobs WHERE id = ? AND hr_username = ?", (job_id, hr_username)
        ).fetchone()


def delete_job(job_id, hr_username):
    with get_connection() as conn:
        conn.execute("DELETE FROM jobs WHERE id = ? AND hr_username = ?", (job_id, hr_username))


# ---------------- CANDIDATES ----------------

def add_candidate(name, email, phone, resume_path, resume_text, hr_username):
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO candidates (name, email, phone, resume_path, resume_text, hr_username)
            VALUES (?,?,?,?,?,?)
            """,
            (name, email, phone, resume_path, resume_text, hr_username),
        )
        return cur.lastrowid


def get_candidates(hr_username):
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM candidates WHERE hr_username = ? ORDER BY id DESC", (hr_username,)
        ).fetchall()


def get_candidate_by_id(candidate_id, hr_username):
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM candidates WHERE id = ? AND hr_username = ?", (candidate_id, hr_username)
        ).fetchone()


def find_candidate_by_email(email, hr_username):
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM candidates WHERE lower(email) = lower(?) AND hr_username = ?",
            (email, hr_username),
        ).fetchone()


def delete_candidate(candidate_id, hr_username):
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM candidates WHERE id = ? AND hr_username = ?", (candidate_id, hr_username)
        )


# ---------------- SCREENING RESULTS ----------------

def upsert_screening_result(candidate_id, job_id, hr_username, score, summary, analysis,
                            breakdown=None, suggested_decision=None, scoring_method=None,
                            extraction_source=None, anonymized=False, flags=None):
    """One row per (candidate, job, hr_user): re-screening replaces, never duplicates."""
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO screening_results
                (candidate_id, job_id, hr_username, match_score, ai_summary, ai_match_analysis,
                 breakdown_json, suggested_decision, scoring_method, extraction_source,
                 anonymized, flags, updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?, CURRENT_TIMESTAMP)
            ON CONFLICT(candidate_id, job_id, hr_username) DO UPDATE SET
                match_score = excluded.match_score,
                ai_summary = excluded.ai_summary,
                ai_match_analysis = excluded.ai_match_analysis,
                breakdown_json = excluded.breakdown_json,
                suggested_decision = excluded.suggested_decision,
                scoring_method = excluded.scoring_method,
                extraction_source = excluded.extraction_source,
                anonymized = excluded.anonymized,
                flags = excluded.flags,
                updated_at = CURRENT_TIMESTAMP
            """,
            (candidate_id, job_id, hr_username, score, summary, analysis,
             json.dumps(breakdown) if breakdown is not None else None,
             suggested_decision, scoring_method, extraction_source,
             1 if anonymized else 0, json.dumps(flags or []))
        )


def get_screening_results(hr_username, job_id=None):
    query = """
        SELECT sr.*, c.name AS candidate_name, j.title AS job_title
        FROM screening_results sr
        JOIN candidates c ON sr.candidate_id = c.id
        JOIN jobs j ON sr.job_id = j.id
        WHERE sr.hr_username = ?
    """
    params = [hr_username]
    if job_id is not None:
        query += " AND sr.job_id = ?"
        params.append(job_id)
    query += " ORDER BY sr.match_score DESC"
    with get_connection() as conn:
        return conn.execute(query, params).fetchall()


def get_existing_screening_result(candidate_id, job_id, hr_username):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT * FROM screening_results
            WHERE candidate_id = ? AND job_id = ? AND hr_username = ?
            """,
            (candidate_id, job_id, hr_username),
        ).fetchone()


# ---------------- APPLICATIONS (pipeline) ----------------

def ensure_application(candidate_id, job_id, hr_username):
    """Link a candidate to a job (idempotent). Returns the application id."""
    with get_connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO applications (candidate_id, job_id, hr_username) VALUES (?,?,?)",
            (candidate_id, job_id, hr_username),
        )
        row = conn.execute(
            "SELECT id FROM applications WHERE candidate_id=? AND job_id=? AND hr_username=?",
            (candidate_id, job_id, hr_username),
        ).fetchone()
        return row["id"]


def get_application(candidate_id, job_id, hr_username):
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM applications WHERE candidate_id=? AND job_id=? AND hr_username=?",
            (candidate_id, job_id, hr_username),
        ).fetchone()


def mark_screened(candidate_id, job_id, hr_username):
    """After AI screening: move New -> Screened. Never overrides a human decision."""
    ensure_application(candidate_id, job_id, hr_username)
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE applications SET status = 'Screened', updated_at = CURRENT_TIMESTAMP
            WHERE candidate_id=? AND job_id=? AND hr_username=? AND status = 'New'
            """,
            (candidate_id, job_id, hr_username),
        )


def set_application_status(candidate_id, job_id, hr_username, status, note=""):
    """Human decision. Recorded in the audit log with the previous status."""
    if status not in STATUSES:
        raise ValueError(f"Invalid status: {status}")
    ensure_application(candidate_id, job_id, hr_username)
    previous = get_application(candidate_id, job_id, hr_username)["status"]
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE applications SET status = ?, hr_note = ?, updated_at = CURRENT_TIMESTAMP
            WHERE candidate_id=? AND job_id=? AND hr_username=?
            """,
            (status, note, candidate_id, job_id, hr_username),
        )
    log_event(hr_username, "status_changed", "application", candidate_id,
              {"job_id": job_id, "from": previous, "to": status, "note": note})


def get_pipeline_for_job(job_id, hr_username):
    """Applications for one job joined with the latest screening, best score first."""
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT a.candidate_id, a.job_id, a.status, a.hr_note, a.updated_at,
                   c.name AS candidate_name, c.email AS candidate_email,
                   sr.match_score, sr.suggested_decision, sr.breakdown_json,
                   sr.ai_summary, sr.ai_match_analysis, sr.flags, sr.anonymized,
                   sr.scoring_method, sr.extraction_source
            FROM applications a
            JOIN candidates c ON a.candidate_id = c.id
            LEFT JOIN screening_results sr
                   ON sr.candidate_id = a.candidate_id AND sr.job_id = a.job_id
                  AND sr.hr_username = a.hr_username
            WHERE a.job_id = ? AND a.hr_username = ?
            ORDER BY (sr.match_score IS NULL), sr.match_score DESC, c.name
            """,
            (job_id, hr_username),
        ).fetchall()


def count_applications(hr_username):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS n FROM applications WHERE hr_username=? GROUP BY status",
            (hr_username,),
        ).fetchall()
    return {r["status"]: r["n"] for r in rows}


# ---------------- INTERVIEWS ----------------

def add_interview_questions(candidate_id, job_id, questions, hr_username):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO interviews (candidate_id, job_id, questions, hr_username) VALUES (?,?,?,?)",
            (candidate_id, job_id, questions, hr_username),
        )


def get_interviews(hr_username):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT i.id, i.candidate_id, i.job_id, c.name AS candidate_name,
                   j.title AS job_title, i.questions, i.created_at
            FROM interviews i
            JOIN candidates c ON i.candidate_id = c.id
            JOIN jobs j ON i.job_id = j.id
            WHERE i.hr_username = ?
            ORDER BY i.id DESC
            """,
            (hr_username,),
        ).fetchall()


def get_existing_interview_questions(candidate_id, job_id, hr_username):
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT questions FROM interviews
            WHERE candidate_id = ? AND job_id = ? AND hr_username = ?
            ORDER BY id DESC LIMIT 1
            """,
            (candidate_id, job_id, hr_username),
        ).fetchone()
    return row["questions"] if row else None
