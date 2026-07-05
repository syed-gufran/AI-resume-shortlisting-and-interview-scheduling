"""
Batch-ingest every resume in a folder through the pipeline.

Usage:
    python -m cli.ingest_folder                     # uses data/sample-resumes
    python -m cli.ingest_folder /path/to/folder
    python -m cli.ingest_folder /path/to/folder --no-schedule
"""
import sys
from pathlib import Path

# Allow running as a plain script too.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import pipeline, extract   # noqa: E402
from core.config import config        # noqa: E402


def main():
    args = [a for a in sys.argv[1:]]
    auto_schedule = "--no-schedule" not in args
    args = [a for a in args if not a.startswith("--")]
    folder = Path(args[0]) if args else config.SAMPLE_DIR

    files = [p for p in sorted(folder.iterdir()) if extract.is_supported(p.name)] \
        if folder.exists() else []
    if not files:
        print(f"No supported resumes found in {folder}")
        return

    print(f"Processing {len(files)} resume(s) from {folder}\n" + "-" * 50)
    summary = {"Shortlisted": 0, "Manual Review": 0, "Rejected": 0,
               "Interview Scheduled": 0, "errors": 0}
    for p in files:
        res = pipeline.process_resume(str(p), filename=p.name,
                                      email_meta={"sender_name": "Batch Ingest"},
                                      auto_schedule=auto_schedule)
        if res["ok"]:
            status = res["status"]
            summary[status] = summary.get(status, 0) + 1
            print(f"✅ {res['name']:<25} score={res['score']:<3} → {status}")
        else:
            summary["errors"] += 1
            print(f"❌ {p.name:<25} {res.get('error')}")

    print("-" * 50)
    print("Summary:", {k: v for k, v in summary.items() if v})


if __name__ == "__main__":
    main()
