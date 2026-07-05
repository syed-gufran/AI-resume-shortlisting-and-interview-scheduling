"""
Step 8 (part 2) — Send the interview invitation email.

Two providers:
  - "console" (default): prints the email to the terminal. No credentials needed,
    so the demo works instantly and no real emails are sent by accident.
  - "smtp": sends a real email (with the .ics attached) via any SMTP server
    (Gmail app password, Outlook, SendGrid, etc.).
"""
import smtplib
from email.message import EmailMessage
from pathlib import Path
from datetime import datetime
from .config import config
from . import logger


def build_invite_email(candidate: dict, when: datetime) -> tuple[str, str]:
    """Return (subject, body) for the interview invitation."""
    name = candidate.get("candidate_name", "Candidate")
    role = candidate.get("current_role") or "the open position"
    slot = when.strftime("%A, %d %B %Y at %I:%M %p")
    subject = f"Interview Invitation — {role} at Anthrasync"
    body = f"""Dear {name},

Thank you for applying to Anthrasync. We were impressed with your background
and would like to invite you to an interview.

  Proposed time : {slot}
  Duration      : {config.INTERVIEW_DURATION_MINUTES} minutes
  Format        : Video call (meeting link will follow)

A calendar invitation (.ics) is attached. Please confirm the slot works for you,
or reply with a couple of alternative times.

We look forward to speaking with you.

Best regards,
Talent Acquisition Team
Anthrasync
"""
    return subject, body


def send_email(to_email: str, subject: str, body: str, attachment_path: str = None) -> dict:
    """Send (or print) an email. Returns a small result dict for logging/UI."""
    if not to_email:
        logger.warn("No recipient email — skipping send")
        return {"sent": False, "reason": "no recipient"}

    if config.EMAIL_PROVIDER == "console":
        print("\n" + "=" * 60)
        print("📧  EMAIL (console mode — not actually sent)")
        print(f"From   : {config.FROM_EMAIL}")
        print(f"To     : {to_email}")
        print(f"Subject: {subject}")
        if attachment_path:
            print(f"Attach : {attachment_path}")
        print("-" * 60)
        print(body)
        print("=" * 60 + "\n")
        return {"sent": True, "provider": "console", "to": to_email}

    # ---- Real SMTP send ----
    msg = EmailMessage()
    msg["From"] = config.FROM_EMAIL
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    if attachment_path and Path(attachment_path).exists():
        data = Path(attachment_path).read_bytes()
        msg.add_attachment(data, maintype="text", subtype="calendar",
                           filename=Path(attachment_path).name)

    try:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT) as server:
            server.starttls()
            server.login(config.SMTP_USER, config.SMTP_PASS)
            server.send_message(msg)
        logger.info("Interview email sent", to=to_email)
        return {"sent": True, "provider": "smtp", "to": to_email}
    except Exception as e:  # noqa: BLE001
        logger.error("SMTP send failed", error=str(e))
        return {"sent": False, "reason": str(e)}
