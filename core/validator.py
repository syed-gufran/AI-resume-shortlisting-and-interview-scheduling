"""
Step 5 — Data Validation & Cleaning.

Takes the raw AI parse + match output and produces a clean, DB-ready record:
  - safe defaults for missing fields
  - de-duplicated skill lists
  - standardized experience (float years) and dates (ISO)
  - validated email & phone (flags kept in `data_quality` for the recruiter)
"""
import re
from datetime import datetime


EMAIL_RE = re.compile(r"^[\w.+-]+@[\w-]+\.[\w.-]+$")
PHONE_RE = re.compile(r"^\+?\d[\d\s().-]{7,}\d$")


def _clean_list(value):
    """De-duplicate a list of strings, trim, drop empties, preserve order."""
    if not isinstance(value, list):
        if value in (None, ""):
            return []
        value = [value]
    seen, out = set(), []
    for item in value:
        if isinstance(item, dict):  # e.g. projects
            out.append(item)
            continue
        s = str(item).strip()
        key = s.lower()
        if s and key not in seen:
            seen.add(key)
            out.append(s)
    return out


def _clean_projects(value):
    out = []
    for p in value or []:
        if isinstance(p, dict):
            name = str(p.get("name", "")).strip()
            desc = str(p.get("description", "")).strip()
            if name:
                out.append({"name": name, "description": desc})
        elif str(p).strip():
            out.append({"name": str(p).strip(), "description": ""})
    return out


def _to_float(value):
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return round(float(value), 1)
    m = re.search(r"\d+(?:\.\d+)?", str(value))
    return round(float(m.group(0)), 1) if m else None


def _valid_email(email):
    return bool(email and EMAIL_RE.match(email.strip()))


def _valid_phone(phone):
    if not phone:
        return False
    digits = re.sub(r"\D", "", phone)
    return 8 <= len(digits) <= 15 and bool(PHONE_RE.match(phone.strip()))


def validate(parsed: dict, matched: dict) -> dict:
    """Merge + clean parse and match outputs into one validated record."""
    parsed = parsed or {}
    matched = matched or {}

    email = (parsed.get("email") or "").strip() or None
    phone = (parsed.get("phone") or "").strip() or None

    quality_flags = []
    if not _valid_email(email):
        quality_flags.append("invalid_or_missing_email")
    if not _valid_phone(phone):
        quality_flags.append("invalid_or_missing_phone")
    if parsed.get("total_experience_years") in (None, ""):
        quality_flags.append("missing_experience")

    # Clamp match score to 0-100 int.
    score = matched.get("match_score")
    try:
        score = max(0, min(100, int(round(float(score)))))
    except (TypeError, ValueError):
        score = None
        quality_flags.append("missing_match_score")

    record = {
        "candidate_name": (parsed.get("candidate_name") or "Unknown Candidate").strip(),
        "email": email,
        "phone": phone,
        "location": (parsed.get("location") or "").strip() or None,
        "current_role": (parsed.get("current_role") or "").strip() or None,
        "current_company": (parsed.get("current_company") or "").strip() or None,
        "experience_years": _to_float(parsed.get("total_experience_years")),
        "education": (parsed.get("education") or "").strip() or None,
        "technical_skills": _clean_list(parsed.get("technical_skills")),
        "soft_skills": _clean_list(parsed.get("soft_skills")),
        "certifications": _clean_list(parsed.get("certifications")),
        "languages": _clean_list(parsed.get("languages")),
        "projects": _clean_projects(parsed.get("projects")),
        "linkedin": (parsed.get("linkedin") or "").strip() or None,

        "match_score": score,
        "matching_skills": _clean_list(matched.get("matching_skills")),
        "missing_skills": _clean_list(matched.get("missing_skills")),
        "relevant_experience": (matched.get("relevant_experience") or "").strip() or None,
        "potential_concerns": (matched.get("potential_concerns") or "").strip() or None,
        "ai_summary": (matched.get("ai_summary") or "").strip() or None,
        "recommendation": (matched.get("recommendation") or "").strip() or None,
    }

    record["data_quality"] = quality_flags  # not a DB column — used by pipeline/UI only
    return record


def standardize_datetime(dt=None) -> str:
    """Return an ISO-8601 timestamp string."""
    return (dt or datetime.now()).isoformat(timespec="seconds")
