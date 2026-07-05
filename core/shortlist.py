"""
Step 7 — Shortlisting logic.

Turns the numeric match score into an application status the recruiter workflow
understands. Thresholds are configurable via .env.

Default criteria (from the assignment):
    score >= 80          -> Shortlisted
    60 <= score < 80     -> Manual Review
    score < 60           -> Rejected
    score is None        -> Manual Review (never auto-reject on missing data)
"""
from .config import config


def decide_status(match_score) -> str:
    if match_score is None:
        # Safer to route unknown scores to a human than to auto-reject.
        return "Manual Review"
    if match_score >= config.SHORTLIST_THRESHOLD:
        return "Shortlisted"
    if match_score >= config.REVIEW_THRESHOLD:
        return "Manual Review"
    return "Rejected"
