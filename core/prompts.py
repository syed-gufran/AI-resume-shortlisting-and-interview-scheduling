"""
AI Prompts — the "brain" of the workflow.

Two prompts:
  1) RESUME_PARSE  — turns raw resume text into structured JSON (Step 3)
  2) JD_MATCH      — scores a candidate against a job description (Step 4)

Design principles used here (prompt engineering):
  - A clear SYSTEM role that forces "JSON only, no prose".
  - An explicit schema with types, so the model can't invent fields.
  - Explicit rules for MISSING data ("use null / empty list") to avoid hallucination.
  - Few-shot-free but tightly constrained — keeps token cost low and output stable.
"""

# ---------------------------------------------------------------------------
# STEP 3 — Resume parsing
# ---------------------------------------------------------------------------

RESUME_PARSE_SYSTEM = (
    "You are an expert technical recruiter and resume parser. "
    "You extract structured data from resumes accurately and never invent "
    "information. You reply with ONE valid JSON object and nothing else — "
    "no markdown, no code fences, no commentary."
)

RESUME_PARSE_USER = """Extract the following fields from the resume text below.

Return a JSON object with EXACTLY these keys:
{{
  "candidate_name": string | null,
  "email": string | null,
  "phone": string | null,
  "location": string | null,
  "total_experience_years": number | null,   // best estimate of total years, e.g. 4.5
  "current_role": string | null,
  "current_company": string | null,
  "education": string | null,                 // highest qualification (degree + field)
  "technical_skills": string[],               // programming langs, tools, frameworks, cloud
  "soft_skills": string[],                    // communication, leadership, etc.
  "certifications": string[],
  "languages": string[],                      // spoken/written languages
  "projects": [ {{ "name": string, "description": string }} ],
  "linkedin": string | null
}}

RULES:
- If a field is not present, use null (for strings/numbers) or [] (for lists).
- Do NOT guess or fabricate. Only extract what is actually written.
- Deduplicate skills. Keep skill names short (e.g. "Python", not "Python programming language").
- For total_experience_years, estimate from the work history if not stated explicitly.
- Output ONLY the JSON object.

RESUME TEXT:
\"\"\"
{resume_text}
\"\"\"
"""


# ---------------------------------------------------------------------------
# STEP 4 — Job-description matching
# ---------------------------------------------------------------------------

JD_MATCH_SYSTEM = (
    "You are a senior technical recruiter evaluating how well a candidate fits "
    "a specific job. You are fair, evidence-based, and consistent. "
    "You reply with ONE valid JSON object and nothing else."
)

JD_MATCH_USER = """Compare the CANDIDATE PROFILE against the JOB DESCRIPTION and score the fit.

Return a JSON object with EXACTLY these keys:
{{
  "match_score": integer,            // 0-100 overall fit
  "matching_skills": string[],       // required skills the candidate HAS
  "missing_skills": string[],        // required skills the candidate LACKS
  "relevant_experience": string,     // 1-2 sentences on their most relevant experience
  "potential_concerns": string,      // gaps, red flags, or "None"
  "ai_summary": string,              // 2-3 sentence overall evaluation for a recruiter
  "recommendation": "Shortlist" | "Review" | "Reject"
}}

SCORING GUIDE (be consistent):
- 80-100: strong match — most required skills + enough experience.
- 60-79 : partial match — some key skills missing or slightly under-experienced.
- 0-59  : weak match — major skill gaps or wrong domain.
Weigh REQUIRED/must-have skills more heavily than nice-to-haves.
Base "recommendation" on the score bands above.

Output ONLY the JSON object.

JOB DESCRIPTION:
\"\"\"
{job_description}
\"\"\"

CANDIDATE PROFILE (JSON):
\"\"\"
{candidate_json}
\"\"\"
"""


# ---------------------------------------------------------------------------
# BONUS — AI-generated interview questions (used on the candidate page)
# ---------------------------------------------------------------------------

INTERVIEW_QUESTIONS_SYSTEM = (
    "You are an interviewer. You write focused, role-specific interview "
    "questions. Reply with ONE JSON object and nothing else."
)

INTERVIEW_QUESTIONS_USER = """Based on the candidate's skills and the role, write 5 interview questions.

Return: {{ "questions": string[] }}  (exactly 5 questions)

Mix: 2 technical (based on their technical_skills), 1 project deep-dive,
1 behavioral, 1 about a MISSING skill to probe their gap.

ROLE: {role}
CANDIDATE SKILLS: {skills}
MISSING SKILLS: {missing}

Output ONLY the JSON object.
"""
