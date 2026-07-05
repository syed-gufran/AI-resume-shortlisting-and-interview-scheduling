"""
Anthropic Claude wrapper.

Exposes ONE function: complete_json(system, user) -> dict.
It calls Claude, then safely extracts the JSON object from the reply.
Includes a small retry loop for transient API errors (scalability/robustness).

If AI_PROVIDER=mock, this module is never called — parser/matcher use heuristics
in mock_ai.py instead, so the app works with zero API keys.
"""
import json
import re
import time
from .config import config
from . import logger

_client = None


def _get_client():
    """Lazily create the Anthropic client (only when actually needed)."""
    global _client
    if _client is None:
        from anthropic import Anthropic  # imported lazily so mock mode needs no key
        if not config.ANTHROPIC_API_KEY:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is empty but AI_PROVIDER=anthropic. "
                "Set the key in .env or use AI_PROVIDER=mock."
            )
        _client = Anthropic(api_key=config.ANTHROPIC_API_KEY)
    return _client


def _extract_json(text: str) -> dict:
    """
    Pull the first valid JSON object out of a model reply.
    Handles accidental ```json fences or leading/trailing prose.
    """
    text = text.strip()
    # Strip markdown code fences if present.
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text).rstrip("`").strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Fall back to the outermost {...} block.
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return json.loads(match.group(0))
    raise ValueError("No JSON object found in model response")


def complete_json(system: str, user: str, retries: int = 2) -> dict:
    """Send a prompt to Claude and return parsed JSON. Retries on transient errors."""
    client = _get_client()
    last_err = None
    for attempt in range(retries + 1):
        try:
            resp = client.messages.create(
                model=config.AI_MODEL,
                max_tokens=config.AI_MAX_TOKENS,
                system=system,
                messages=[{"role": "user", "content": user}],
            )
            text = "".join(
                block.text for block in resp.content if getattr(block, "type", "") == "text"
            )
            return _extract_json(text)
        except Exception as e:  # noqa: BLE001 — we want to retry on anything transient
            last_err = e
            logger.warn("AI call failed, retrying", attempt=attempt + 1, error=str(e))
            time.sleep(1.5 * (attempt + 1))  # simple backoff
    raise RuntimeError(f"AI call failed after {retries + 1} attempts: {last_err}")
