"""
Database access layer (SQLite).

All SQL lives here so the rest of the app works with plain Python dicts.
List fields (skills, projects, ...) are transparently JSON-encoded/decoded.
"""
import json
import sqlite3
from datetime import datetime
from .config import config
from . import logger

# Columns that hold JSON arrays/objects.
JSON_FIELDS = [
    "technical_skills", "soft_skills", "certifications",
    "languages", "projects", "matching_skills", "missing_skills",
]


def _connect():
    conn = sqlite3.connect(config.DB_FILE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db():
    """Create tables on first run (safe to call repeatedly)."""
    with _connect() as conn:
        conn.executescript(config.SCHEMA_FILE.read_text(encoding="utf-8"))
    logger.info("Database ready", path=str(config.DB_FILE))


def _encode(record: dict) -> dict:
    out = dict(record)
    for f in JSON_FIELDS:
        if f in out and not isinstance(out[f], str):
            out[f] = json.dumps(out[f] or [])
    return out


def _decode(row) -> dict:
    if row is None:
        return None
    out = dict(row)
    for f in JSON_FIELDS:
        try:
            out[f] = json.loads(out.get(f) or "[]")
        except (json.JSONDecodeError, TypeError):
            out[f] = []
    return out


# ---------------- Candidate CRUD ----------------

def insert_candidate(record: dict) -> int:
    data = _encode(record)
    cols = list(data.keys())
    placeholders = ", ".join(f":{c}" for c in cols)
    sql = f"INSERT INTO candidates ({', '.join(cols)}) VALUES ({placeholders})"
    with _connect() as conn:
        cur = conn.execute(sql, data)
        cid = cur.lastrowid
    log_activity(cid, "ingested", record.get("resume_filename", ""))
    return cid


def update_candidate(cid: int, patch: dict):
    if not patch:
        return
    data = _encode(patch)
    data["updated_at"] = datetime.now().isoformat(timespec="seconds")
    set_clause = ", ".join(f"{c} = :{c}" for c in data.keys())
    data["_id"] = cid
    with _connect() as conn:
        conn.execute(f"UPDATE candidates SET {set_clause} WHERE id = :_id", data)


def get_candidate(cid: int) -> dict:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM candidates WHERE id = ?", (cid,)).fetchone()
    return _decode(row)


def list_candidates(status=None, job_id=None, sort="match_score") -> list:
    where, params = [], {}
    if status:
        where.append("application_status = :status")
        params["status"] = status
    if job_id:
        where.append("job_id = :job_id")
        params["job_id"] = job_id
    where_sql = f"WHERE {' AND '.join(where)}" if where else ""
    sort = sort if sort in ("match_score", "created_at", "candidate_name") else "match_score"
    sql = f"SELECT * FROM candidates {where_sql} ORDER BY {sort} DESC, created_at DESC"
    with _connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [_decode(r) for r in rows]


def find_duplicate(email=None, candidate_name=None, phone=None) -> dict:
    """Duplicate detection (bonus): same email, OR same name + phone."""
    with _connect() as conn:
        if email:
            row = conn.execute(
                "SELECT * FROM candidates WHERE lower(email) = lower(?) ORDER BY id LIMIT 1",
                (email,),
            ).fetchone()
            if row:
                return _decode(row)
        if candidate_name and phone:
            row = conn.execute(
                "SELECT * FROM candidates WHERE lower(candidate_name) = lower(?) "
                "AND phone = ? ORDER BY id LIMIT 1",
                (candidate_name, phone),
            ).fetchone()
            if row:
                return _decode(row)
    return None


def stats() -> dict:
    sql = """
        SELECT
            COUNT(*)                                              AS total,
            SUM(application_status = 'Shortlisted')               AS shortlisted,
            SUM(application_status = 'Manual Review')             AS review,
            SUM(application_status = 'Rejected')                  AS rejected,
            SUM(application_status = 'Interview Scheduled')       AS interviews,
            SUM(application_status = 'New')                       AS new_
        FROM candidates
    """
    with _connect() as conn:
        row = conn.execute(sql).fetchone()
    return {k: (v or 0) for k, v in dict(row).items()}


# ---------------- Activity log ----------------

def log_activity(candidate_id, event, detail=""):
    try:
        with _connect() as conn:
            conn.execute(
                "INSERT INTO activity_log (candidate_id, event, detail) VALUES (?, ?, ?)",
                (candidate_id, event, str(detail)[:500]),
            )
    except Exception as e:
        logger.warn("activity_log write failed", error=str(e))


def get_activity(candidate_id) -> list:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM activity_log WHERE candidate_id = ? ORDER BY id", (candidate_id,)
        ).fetchall()
    return [dict(r) for r in rows]


# Initialize on import so the app is always ready.
init_db()
