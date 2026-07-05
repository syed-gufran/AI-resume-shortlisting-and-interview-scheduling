"""
Step 1 — Monitor the recruitment inbox (IMAP).

Connects to an inbox, finds UNSEEN emails, and yields any PDF/DOCX attachments
along with the email metadata (sender name/email, subject, received time).
Emails without a supported attachment are ignored.

This is optional: leave IMAP_ENABLED=false and use folder ingestion / manual
upload for the demo. When enabled, `poll_inbox()` returns a list of saved
attachments ready for the pipeline.
"""
import email
from email.header import decode_header
from email.utils import parseaddr, parsedate_to_datetime
from pathlib import Path
from datetime import datetime
from .config import config
from .extract import is_supported
from . import logger


def _decode(value):
    if not value:
        return ""
    parts = decode_header(value)
    out = ""
    for text, enc in parts:
        out += text.decode(enc or "utf-8", errors="ignore") if isinstance(text, bytes) else text
    return out


def poll_inbox(mark_seen: bool = True) -> list:
    """
    Return a list of dicts:
      { path, filename, mimetype, sender_name, sender_email, subject, received_at }
    """
    if not config.IMAP_ENABLED:
        logger.warn("IMAP disabled — set IMAP_ENABLED=true in .env to poll a real inbox")
        return []

    import imaplib  # stdlib IMAP client

    results = []
    imap = imaplib.IMAP4_SSL(config.IMAP_HOST, config.IMAP_PORT)
    try:
        imap.login(config.IMAP_USER, config.IMAP_PASS)
        imap.select("INBOX")
        status, data = imap.search(None, "UNSEEN")
        if status != "OK":
            return []
        ids = data[0].split()
        logger.info("Inbox polled", unseen=len(ids))

        for num in ids:
            status, msg_data = imap.fetch(num, "(RFC822)")
            if status != "OK":
                continue
            msg = email.message_from_bytes(msg_data[0][1])

            sender_name, sender_email = parseaddr(msg.get("From", ""))
            subject = _decode(msg.get("Subject", ""))
            try:
                received = parsedate_to_datetime(msg.get("Date")).isoformat()
            except Exception:
                received = datetime.now().isoformat()

            saved_any = False
            for part in msg.walk():
                filename = part.get_filename()
                if not filename:
                    continue
                filename = _decode(filename)
                if not is_supported(filename):
                    continue
                payload = part.get_payload(decode=True)
                if not payload:
                    continue
                dest = Path(config.UPLOAD_DIR) / f"{num.decode()}_{filename}"
                dest.write_bytes(payload)
                results.append({
                    "path": str(dest),
                    "filename": filename,
                    "mimetype": part.get_content_type(),
                    "sender_name": sender_name or sender_email,
                    "sender_email": sender_email,
                    "subject": subject,
                    "received_at": received,
                })
                saved_any = True

            if not saved_any:
                logger.info("Email ignored (no supported attachment)", subject=subject)
            if mark_seen:
                imap.store(num, "+FLAGS", "\\Seen")
    finally:
        try:
            imap.logout()
        except Exception:
            pass
    return results
