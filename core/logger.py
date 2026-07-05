"""
Tiny logger: prints readable lines to the console AND appends JSON lines
to data/app.log, so every pipeline run is auditable (logging/monitoring bonus).
"""
import json
from datetime import datetime
from .config import config


def _write(level, message, **meta):
    ts = datetime.now().isoformat(timespec="seconds")
    line = f"[{ts}] {level.upper():5} — {message}"
    if meta:
        line += f" {json.dumps(meta, default=str)}"
    print(line)
    try:
        with open(config.LOG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(
                {"ts": ts, "level": level, "message": message, "meta": meta},
                default=str,
            ) + "\n")
    except Exception:
        pass  # logging must never crash the pipeline


def info(message, **meta):
    _write("info", message, **meta)


def warn(message, **meta):
    _write("warn", message, **meta)


def error(message, **meta):
    _write("error", message, **meta)
