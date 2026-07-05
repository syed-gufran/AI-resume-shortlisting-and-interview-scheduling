"""
Step 4 — Job-Description Matching (dispatcher) + interview-question generation.
"""
import json
from .config import config
from . import prompts, mock_ai, ai_client, logger


def match(job_description: str, candidate: dict) -> dict:
    if config.AI_PROVIDER == "anthropic":
        logger.info("Matching candidate to JD with Claude")
        # Send a trimmed candidate profile so the model focuses on what matters.
        profile = {
            k: candidate.get(k)
            for k in ("candidate_name", "total_experience_years", "current_role",
                      "current_company", "education", "technical_skills",
                      "soft_skills", "certifications", "projects")
        }
        user = prompts.JD_MATCH_USER.format(
            job_description=job_description[:8000],
            candidate_json=json.dumps(profile, ensure_ascii=False),
        )
        return ai_client.complete_json(prompts.JD_MATCH_SYSTEM, user)

    logger.info("Matching candidate to JD with mock engine")
    return mock_ai.match(job_description, candidate)


def interview_questions(role, skills, missing) -> list:
    if config.AI_PROVIDER == "anthropic":
        user = prompts.INTERVIEW_QUESTIONS_USER.format(
            role=role or "the role",
            skills=", ".join(skills or []),
            missing=", ".join(missing or []),
        )
        data = ai_client.complete_json(prompts.INTERVIEW_QUESTIONS_SYSTEM, user)
    else:
        data = mock_ai.interview_questions(role, skills, missing)
    return data.get("questions", [])
