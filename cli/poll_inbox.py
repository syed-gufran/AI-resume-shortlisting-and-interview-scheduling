"""
Poll the email inbox once and run every attached resume through the pipeline.

Usage:
    python -m cli.poll_inbox

Requires IMAP_ENABLED=true and IMAP_* settings in .env.
Run this on a schedule (cron / Task Scheduler) for continuous monitoring.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import inbox, pipeline   # noqa: E402


def main():
    attachments = inbox.poll_inbox()
    if not attachments:
        print("No new resumes found.")
        return
    print(f"Found {len(attachments)} attachment(s).")
    for att in attachments:
        res = pipeline.process_resume(
            att["path"], filename=att["filename"],
            mimetype=att["mimetype"], email_meta=att)
        if res["ok"]:
            print(f"✅ {res['name']} — {res['score']}/100 → {res['status']}")
        else:
            print(f"❌ {att['filename']}: {res.get('error')}")


if __name__ == "__main__":
    main()
