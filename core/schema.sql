-- ============================================================
--  Database Schema — Candidate records
--  Engine: SQLite (zero-config, file-based, easy to demo & inspect).
--  Contains every column from the assignment's schema table.
--  List-type fields (skills, languages, projects) are stored as JSON
--  text arrays so they stay structured but remain human-readable.
-- ============================================================

CREATE TABLE IF NOT EXISTS candidates (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,

    -- ---- Candidate profile (Step 3: AI parsing) ----
    candidate_name      TEXT,
    email               TEXT,
    phone               TEXT,
    location            TEXT,
    current_role        TEXT,
    current_company     TEXT,
    experience_years    REAL,               -- standardized to a number of years
    education           TEXT,               -- highest qualification
    technical_skills    TEXT DEFAULT '[]',  -- JSON array
    soft_skills         TEXT DEFAULT '[]',  -- JSON array
    certifications      TEXT DEFAULT '[]',  -- JSON array
    languages           TEXT DEFAULT '[]',  -- JSON array
    projects            TEXT DEFAULT '[]',  -- JSON array of {name, description}
    linkedin            TEXT,

    -- ---- Job-description matching (Step 4) ----
    match_score         INTEGER,            -- 0-100
    matching_skills     TEXT DEFAULT '[]',  -- JSON array
    missing_skills      TEXT DEFAULT '[]',  -- JSON array
    relevant_experience TEXT,
    potential_concerns  TEXT,
    ai_summary          TEXT,
    recommendation      TEXT,               -- Shortlist / Review / Reject (AI suggestion)

    -- ---- Recruiter workflow (Steps 7 & 9) ----
    application_status  TEXT DEFAULT 'New', -- New / Shortlisted / Manual Review / Rejected / Interview Scheduled
    recruiter_notes     TEXT DEFAULT '',
    job_id              TEXT,               -- which job description this was matched against

    -- ---- Source email metadata (Step 1) ----
    sender_name         TEXT,
    sender_email        TEXT,
    email_subject       TEXT,
    received_at         TEXT,               -- ISO timestamp

    -- ---- Resume attachment (Step 6) ----
    resume_filename     TEXT,               -- original file name
    resume_path         TEXT,               -- stored path on disk
    resume_mimetype     TEXT,

    -- ---- Interview (Step 8) ----
    interview_at        TEXT,               -- ISO timestamp of scheduled interview
    calendar_file       TEXT,               -- path to generated .ics invite

    -- ---- Bookkeeping ----
    duplicate_of        INTEGER,            -- id of earlier record if this is a duplicate (bonus)
    created_at          TEXT DEFAULT (datetime('now')),
    updated_at          TEXT DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_candidates_email  ON candidates(email);
CREATE INDEX IF NOT EXISTS idx_candidates_status ON candidates(application_status);
CREATE INDEX IF NOT EXISTS idx_candidates_score  ON candidates(match_score);

-- Audit log of every automated action (bonus: monitoring)
CREATE TABLE IF NOT EXISTS activity_log (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    candidate_id INTEGER,
    event        TEXT,      -- 'ingested','parsed','matched','shortlisted','interview_scheduled', ...
    detail       TEXT,
    created_at   TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (candidate_id) REFERENCES candidates(id)
);
