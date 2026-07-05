"""
The Pipeline — orchestrates Steps 2 → 8 for a single resume.

    extract text  ->  AI parse  ->  AI match  ->  validate  ->
    dedupe check  ->  store      ->  shortlist ->  (auto) schedule interview

Every step is wrapped so one failure produces a clear error instead of crashing
the whole batch (error handling / scalability). Returns a result dict the UI
and CLI can display.
"""
import shutil
from pathlib import Path
from datetime import datetime

from .config import config
from . import (db, extract, parser, matcher, validator, shortlist,
               calendar_ics, emailer, logger)


def load_job_description() -> str:
    if Path(config.JOB_DESC_FILE).exists():
        return Path(config.JOB_DESC_FILE).read_text(encoding="utf-8")
    return "Software Engineer. Skills: Python, SQL. 2+ years experience."


def _store_resume_copy(src_path: str, filename: str) -> str:
    """Keep the original resume with the record (Step 6: attach resume)."""
    Path(config.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    dest = Path(config.UPLOAD_DIR) / f"{stamp}_{filename}"
    try:
        if Path(src_path).resolve() != dest.resolve():
            shutil.copy2(src_path, dest)
        else:
            return src_path
    except Exception as e:  # noqa: BLE001
        logger.warn("Could not copy resume", error=str(e))
        return src_path
    return str(dest)


def process_resume(
    file_path: str,
    filename: str = None,
    mimetype: str = None,
    email_meta: dict = None,
    job_id: str = "default",
    auto_schedule: bool = True,
) -> dict:
    """
    Run the full pipeline for ONE resume file. Never raises — always returns a
    result dict: { ok, candidate_id, status, score, error, duplicate_of, ... }.
    """
    filename = filename or Path(file_path).name
    email_meta = email_meta or {}
    result = {"ok": False, "filename": filename, "candidate_id": None}

    # ---- Step 2: extract text ----
    try:
        if not extract.is_supported(filename):
            result["error"] = f"Unsupported format ({Path(filename).suffix})"
            logger.warn("Skipped unsupported file", filename=filename)
            return result
        text = extract.extract_text(file_path)
        if len(text.strip()) < 30:
            result["error"] = "Resume text too short / not readable"
            return result
    except Exception as e:  # noqa: BLE001
        result["error"] = f"Text extraction failed: {e}"
        logger.error("Extraction failed", filename=filename, error=str(e))
        return result

    # ---- Step 3: AI parse ----
    try:
        parsed = parser.parse_resume(text)
    except Exception as e:  # noqa: BLE001
        result["error"] = f"AI parsing failed: {e}"
        logger.error("Parse failed", filename=filename, error=str(e))
        return result

    # ---- Step 4: AI match ----
    try:
        jd = load_job_description()
        matched = matcher.match(jd, parsed)
    except Exception as e:  # noqa: BLE001
        result["error"] = f"AI matching failed: {e}"
        logger.error("Match failed", filename=filename, error=str(e))
        return result

    # ---- Step 5: validate & clean ----
    record = validator.validate(parsed, matched)
    data_quality = record.pop("data_quality", [])

    # ---- Duplicate detection (bonus) ----
    dup = db.find_duplicate(
        email=record.get("email"),
        candidate_name=record.get("candidate_name"),
        phone=record.get("phone"),
    )

    # ---- Attach source metadata + resume file (Steps 1 & 6) ----
    stored_path = _store_resume_copy(file_path, filename)
    record.update({
        "job_id": job_id,
        "sender_name": email_meta.get("sender_name"),
        "sender_email": email_meta.get("sender_email") or record.get("email"),
        "email_subject": email_meta.get("subject"),
        "received_at": email_meta.get("received_at") or validator.standardize_datetime(),
        "resume_filename": filename,
        "resume_path": stored_path,
        "resume_mimetype": mimetype,
        "duplicate_of": dup["id"] if dup else None,
    })

    # ---- Step 7: shortlist status ----
    status = shortlist.decide_status(record.get("match_score"))
    if dup:
        status = "Manual Review"  # let a human decide on duplicates
        record["recruiter_notes"] = f"Possible duplicate of candidate #{dup['id']}."
    record["application_status"] = status

    # ---- Step 6: store ----
    candidate_id = db.insert_candidate(record)
    db.log_activity(candidate_id, "parsed", f"skills={len(record['technical_skills'])}")
    db.log_activity(candidate_id, "matched", f"score={record['match_score']}")
    db.log_activity(candidate_id, "shortlisted", status)

    result.update({
        "ok": True,
        "candidate_id": candidate_id,
        "name": record["candidate_name"],
        "score": record["match_score"],
        "status": status,
        "recommendation": record["recommendation"],
        "duplicate_of": record["duplicate_of"],
        "data_quality": data_quality,
    })

    # ---- Step 8: auto-schedule interview for shortlisted candidates ----
    if auto_schedule and status == "Shortlisted" and not dup:
        try:
            sched = schedule_interview(candidate_id)
            result["interview_at"] = sched.get("interview_at")
            result["status"] = "Interview Scheduled"
        except Exception as e:  # noqa: BLE001
            logger.error("Auto-schedule failed", candidate_id=candidate_id, error=str(e))
            result["schedule_error"] = str(e)

    logger.info("Resume processed", candidate_id=candidate_id, status=result["status"],
                score=record["match_score"])
    return result


def schedule_interview(candidate_id: int, when: datetime = None) -> dict:
    """
    Step 8 — create calendar invite, send email, set status = Interview Scheduled.
    Callable automatically (from the pipeline) or manually (recruiter button).
    """
    candidate = db.get_candidate(candidate_id)
    if not candidate:
        raise ValueError(f"Candidate {candidate_id} not found")

    ics_path, slot = calendar_ics.create_invite(candidate, when)
    subject, body = emailer.build_invite_email(candidate, slot)
    send_result = emailer.send_email(candidate.get("email"), subject, body, ics_path)

    db.update_candidate(candidate_id, {
        "application_status": "Interview Scheduled",
        "interview_at": slot.isoformat(timespec="seconds"),
        "calendar_file": ics_path,
    })
    db.log_activity(candidate_id, "interview_scheduled",
                    f"{slot.isoformat()} email_sent={send_result.get('sent')}")
    logger.info("Interview scheduled", candidate_id=candidate_id, when=slot.isoformat())
    return {
        "candidate_id": candidate_id,
        "interview_at": slot.isoformat(timespec="seconds"),
        "calendar_file": ics_path,
        "email": send_result,
    }
