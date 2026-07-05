"""
Step 8 (part 1) — Calendar event.

Generates a standard .ics calendar invite that opens in Google Calendar,
Outlook, or Apple Calendar. Using .ics keeps the solution portable (no OAuth
needed for the demo) while being production-real — the same file attaches to
the invite email. Swap-in point for the Google Calendar API is documented in
the README.
"""
from datetime import datetime, timedelta
from pathlib import Path
from ics import Calendar, Event
from .config import config


def next_business_datetime(lead_days: int, hour: int = 10) -> datetime:
    """A slot `lead_days` business days from now, at `hour`:00 local time."""
    day = datetime.now().replace(hour=hour, minute=0, second=0, microsecond=0)
    added = 0
    while added < lead_days:
        day += timedelta(days=1)
        if day.weekday() < 5:  # Mon-Fri
            added += 1
    return day


def create_invite(candidate: dict, when: datetime = None) -> tuple[str, datetime]:
    """
    Build an .ics file for the interview and return (file_path, when).
    """
    when = when or next_business_datetime(config.INTERVIEW_LEAD_DAYS)
    duration = timedelta(minutes=config.INTERVIEW_DURATION_MINUTES)

    cal = Calendar()
    ev = Event()
    ev.name = f"Interview — {candidate.get('candidate_name', 'Candidate')} " \
              f"({candidate.get('current_role') or 'Applicant'})"
    ev.begin = when
    ev.duration = duration
    ev.location = "Google Meet / link to be shared"
    ev.organizer = config.INTERVIEW_ORGANIZER_EMAIL
    ev.description = (
        f"Interview for role match score {candidate.get('match_score')}/100.\n"
        f"Candidate: {candidate.get('candidate_name')} <{candidate.get('email')}>\n"
        f"Summary: {candidate.get('ai_summary') or ''}"
    )
    if candidate.get("email"):
        ev.add_attendee(candidate["email"])
    cal.events.add(ev)

    Path(config.CALENDAR_DIR).mkdir(parents=True, exist_ok=True)
    safe = "".join(c for c in candidate.get("candidate_name", "candidate")
                   if c.isalnum() or c in " _-").strip().replace(" ", "_")
    out = Path(config.CALENDAR_DIR) / f"interview_{candidate.get('id', 'x')}_{safe}.ics"
    out.write_text(cal.serialize(), encoding="utf-8")
    return str(out), when
