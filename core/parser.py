"""
Step 3 — AI Resume Parsing (dispatcher).

Picks the AI provider based on config and returns structured candidate data.
Real Claude when AI_PROVIDER=anthropic, heuristics when AI_PROVIDER=mock.
"""
from .config import config
from . import prompts, mock_ai, ai_client, logger


def parse_resume(resume_text: str) -> dict:
    if not resume_text or not resume_text.strip():
        raise ValueError("Empty resume text — nothing to parse.")

    if config.AI_PROVIDER == "anthropic":
        logger.info("Parsing resume with Claude", model=config.AI_MODEL)
        user = prompts.RESUME_PARSE_USER.format(resume_text=resume_text[:12000])
        return ai_client.complete_json(prompts.RESUME_PARSE_SYSTEM, user)

    logger.info("Parsing resume with mock engine")
    return mock_ai.parse_resume(resume_text)
