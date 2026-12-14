import sqlite3
from contextlib import contextmanager
from pathlib import Path

from config import settings


@contextmanager
def get_connection():
    """Yield a SQLite connection that is always committed/rolled back and closed.

    Usage:
        with get_connection() as conn:
            conn.execute(...)
    """
    path = Path(settings.DATABASE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _columns(conn, table):
    return [row["name"] for row in conn.execute(f"PRAGMA table_info({table})")]


def add_column_if_not_exists(conn, table_name, column_name, column_type):
    """SQLite does not update old tables when CREATE TABLE changes; add columns safely."""
    if column_name not in _columns(conn, table_name):
        conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}")


SCHEMA = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'HR',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        department TEXT,
        description TEXT,
        required_skills TEXT,
        nice_to_have_skills TEXT,
        experience_required TEXT,
        min_education TEXT,
        hr_username TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS candidates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT,
        phone TEXT,
        resume_path TEXT,
        resume_text TEXT,
        hr_username TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS screening_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        candidate_id INTEGER NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
        job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
        match_score REAL,
        ai_summary TEXT,
        ai_match_analysis TEXT,
        breakdown_json TEXT,
        suggested_decision TEXT,
        scoring_method TEXT,
        extraction_source TEXT,
        anonymized INTEGER DEFAULT 0,
        flags TEXT,
        hr_username TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS applications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        candidate_id INTEGER NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
        job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
        status TEXT NOT NULL DEFAULT 'New',
        hr_note TEXT,
        hr_username TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS interviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        candidate_id INTEGER NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
        job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
        questions TEXT,
        hr_username TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        hr_username TEXT,
        action TEXT NOT NULL,
        entity_type TEXT,
        entity_id INTEGER,
        details TEXT
    )
    """,
]


def init_db():
    with get_connection() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        for statement in SCHEMA:
            conn.execute(statement)

        # ---- migrations for databases created by older versions ----
        for table in ("jobs", "candidates", "screening_results", "interviews"):
            add_column_if_not_exists(conn, table, "hr_username", "TEXT")
        add_column_if_not_exists(conn, "users", "created_at", "TIMESTAMP")
        add_column_if_not_exists(conn, "jobs", "nice_to_have_skills", "TEXT")
        add_column_if_not_exists(conn, "jobs", "min_education", "TEXT")
        for column, ctype in (
            ("breakdown_json", "TEXT"),
            ("suggested_decision", "TEXT"),
            ("scoring_method", "TEXT"),
            ("extraction_source", "TEXT"),
            ("anonymized", "INTEGER DEFAULT 0"),
            ("flags", "TEXT"),
            ("updated_at", "TIMESTAMP"),
        ):
            add_column_if_not_exists(conn, "screening_results", column, ctype)

        # Old records without an owner would vanish after per-user filtering.
        for table in ("jobs", "candidates", "screening_results", "interviews"):
            conn.execute(f"UPDATE {table} SET hr_username = 'admin' WHERE hr_username IS NULL")

        # Old versions inserted a new screening row on every click: keep only the newest.
        conn.execute(
            """
            DELETE FROM screening_results WHERE id NOT IN (
                SELECT MAX(id) FROM screening_results
                GROUP BY candidate_id, job_id, hr_username
            )
            """
        )

        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS ux_screening ON screening_results(candidate_id, job_id, hr_username)"
        )
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS ux_application ON applications(candidate_id, job_id, hr_username)"
        )
        conn.execute("CREATE INDEX IF NOT EXISTS ix_jobs_user ON jobs(hr_username)")
        conn.execute("CREATE INDEX IF NOT EXISTS ix_cand_user ON candidates(hr_username)")
        conn.execute("CREATE INDEX IF NOT EXISTS ix_cand_email ON candidates(hr_username, email)")
        conn.execute("CREATE INDEX IF NOT EXISTS ix_app_job ON applications(job_id, hr_username)")
        conn.execute("CREATE INDEX IF NOT EXISTS ix_audit_user ON audit_log(hr_username, created_at)")
