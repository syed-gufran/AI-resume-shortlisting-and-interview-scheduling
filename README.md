# AI Resume Screening & Interview Scheduling

**Task 3 — Round 3 Technical Assignment (AI Engineer)**

An AI-powered recruitment workflow that automatically:
1. ingests resumes (email inbox, folder, or manual upload),
2. extracts text from **PDF / DOCX**,
3. parses them into structured data with an **LLM (Claude)**,
4. scores each candidate against a **Job Description**,
5. cleans & validates the data,
6. stores a candidate record in a **database** (with the original resume),
7. **shortlists** using the match score,
8. **auto-schedules an interview** (calendar invite + email) for shortlisted candidates,
9. and gives recruiters a **dashboard** to review, edit and override everything.

> **Stack:** Python · SQLite · Streamlit (UI) · Anthropic Claude
> **Runs with zero API keys** in `mock` mode, so a reviewer can try it in 2 minutes.

---

## 1. Quick Start (2 minutes, no keys needed)

```bash
# 1. create a virtual environment
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 2. install dependencies
pip install -r requirements.txt

# 3. create your config (defaults are demo-safe: mock AI + console email)
cp .env.example .env

# 4a. run the sample resumes (PDF + DOCX) through the pipeline (CLI)
python -m cli.ingest_folder

# 4b. OR launch the recruiter dashboard
streamlit run app.py
```

Open the dashboard at **http://localhost:8501**.

### Turning on the real AI (your Claude key)
Edit `.env`:
```env
AI_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...      # your key — never commit this
AI_MODEL=claude-sonnet-5
```
That's the only change needed — everything else works the same.

---

## 2. How it maps to the assignment

| Step | Requirement | Where it lives |
|------|-------------|----------------|
| 1 | Monitor inbox, capture email metadata | `core/inbox.py` (IMAP) + `cli/poll_inbox.py` |
| 2 | Extract text from PDF/DOCX | `core/extract.py` |
| 3 | AI resume parsing → JSON | `core/parser.py` + `core/prompts.py` |
| 4 | Job-description matching (score, gaps, summary) | `core/matcher.py` + `core/prompts.py` |
| 5 | Data validation & cleaning | `core/validator.py` |
| 6 | Store candidate + attach resume | `core/db.py` + `core/schema.sql` |
| 7 | Shortlisting logic | `core/shortlist.py` |
| 8 | Interview scheduling (calendar + email) | `core/calendar_ics.py` + `core/emailer.py` |
| 9 | Manual recruiter review / override | `app.py` (Candidate Detail page) |
| — | Orchestration of steps 2→8 | `core/pipeline.py` |

**Bonus features included:** duplicate-candidate detection, AI-generated interview
questions, editable job description (multi-JD ready), activity log / monitoring,
retry on AI failures, and unit + end-to-end tests.

---

## 3. Architecture (one glance)

```
Email inbox / folder / manual upload
                │
                ▼
   extract.py  (PDF · DOCX · TXT → text)
                │
                ▼
   parser.py   ── Claude ─▶ structured candidate JSON     (Step 3)
                │
                ▼
   matcher.py  ── Claude ─▶ match score + gaps + summary   (Step 4)
                │
                ▼
   validator.py  (clean, dedupe, standardize, validate)    (Step 5)
                │
                ▼
   pipeline.py ─ dedupe check ─▶ db.py (SQLite)             (Step 6)
                │
                ▼
   shortlist.py  (score → status)                          (Step 7)
                │  if Shortlisted
                ▼
   calendar_ics.py + emailer.py  (invite + email)          (Step 8)
                │
                ▼
   app.py  (Streamlit dashboard: review / edit / override) (Step 9)
```

Everything flows through **`pipeline.py`**, which wraps each step in error handling
so one bad resume never breaks a batch.

---

## 4. AI Prompts

Both prompts are in **`core/prompts.py`** and are designed to be robust:

- A strict **system role** forcing *"reply with ONE valid JSON object, no prose"*.
- An **explicit schema** (field names + types) so the model can't invent fields.
- **Rules for missing data** (`null` / `[]`) to prevent hallucination.
- The reply is defensively parsed (`ai_client._extract_json`) to survive stray
  markdown fences or extra text.

Prompts used:
1. `RESUME_PARSE_*` — extract structured candidate data (Step 3).
2. `JD_MATCH_*` — score the candidate vs the JD with a consistent scoring guide (Step 4).
3. `INTERVIEW_QUESTIONS_*` — generate role-specific interview questions (bonus).

---

## 5. Database Schema

SQLite, defined in **`core/schema.sql`**. One `candidates` table containing every
field from the assignment's schema table, plus an `activity_log` table for audit.
List fields (skills, languages, projects, matching/missing skills) are stored as
JSON arrays and decoded automatically by `core/db.py`.

Key columns: `candidate_name, email, phone, location, current_role,
current_company, experience_years, education, technical_skills, soft_skills,
certifications, languages, projects, match_score, matching_skills, missing_skills,
ai_summary, recommendation, application_status, recruiter_notes,
resume_path, email_subject, sender_email, received_at, interview_at`.

Statuses: `New → Shortlisted / Manual Review / Rejected → Interview Scheduled`.

---

## 6. Shortlisting logic (Step 7)

| Match score | Status |
|-------------|--------|
| ≥ 80 | Shortlisted (interview auto-scheduled) |
| 60–79 | Manual Review |
| < 60 | Rejected |
| no score / duplicate | Manual Review (never auto-reject on uncertainty) |

Thresholds are configurable in `.env` (`SHORTLIST_THRESHOLD`, `REVIEW_THRESHOLD`).

---

## 7. Environment Variables

All optional — defaults make the app run offline. Full list in `.env.example`.

| Variable | Default | Purpose |
|----------|---------|---------|
| `AI_PROVIDER` | `mock` | `anthropic` for real Claude, `mock` for offline |
| `ANTHROPIC_API_KEY` | *(empty)* | your Claude key (only if provider=anthropic) |
| `AI_MODEL` | `claude-sonnet-5` | model id |
| `SHORTLIST_THRESHOLD` / `REVIEW_THRESHOLD` | `80` / `60` | shortlisting bands |
| `EMAIL_PROVIDER` | `console` | `smtp` to actually send, `console` to print |
| `SMTP_*` / `FROM_EMAIL` | *(empty)* | outgoing email (interview invites) |
| `IMAP_ENABLED` / `IMAP_*` | `false` | live inbox monitoring |
| `INTERVIEW_LEAD_DAYS` / `INTERVIEW_DURATION_MINUTES` | `3` / `45` | interview slot |

---

## 8. Running the tests

```bash
python -m unittest -v          # or: python -m pytest -q
```
Covers validation/cleaning, shortlisting thresholds, mock AI parsing/matching,
and a full end-to-end pipeline run.

---

## 9. Deliverables in this repo

- **Source code** — `core/`, `app.py`, `cli/`
- **Database schema** — `core/schema.sql`
- **AI prompts** — `core/prompts.py`
- **Sample resumes + job description** — `data/sample-resumes/`, `data/job-description.md`
- **README** — this file
- **Tests** — `tests/test_pipeline.py`

---

## 10. Assumptions & Notes

- **Database:** SQLite is used for zero-setup portability. It fully satisfies
  "store a candidate record" (the assignment allows Airtable/Notion/NocoDB — SQLite
  is the equivalent, and `core/db.py` is the single place that talks to it).
- **Calendar:** interview invites are generated as standard **`.ics`** files (open
  in Google/Outlook/Apple Calendar) so no OAuth setup is needed to run the demo.
- **Email:** `console` mode prints invites to the terminal so no real emails are
  sent during a demo. Set `EMAIL_PROVIDER=smtp` for real sending.
- **Mock AI:** the offline `mock` engine (`core/mock_ai.py`) exists so the project
  runs and is testable without an API key or cost. Real Claude is one env flag away.
- **Security:** secrets live only in `.env` (git-ignored); no keys are committed.
# AI-resume-shortlisting-and-interview-scheduling
