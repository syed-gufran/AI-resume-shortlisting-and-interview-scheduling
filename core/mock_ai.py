"""
Offline "mock" AI engine (AI_PROVIDER=mock).

This lets the ENTIRE app run and demo with ZERO API keys or cost.
It uses simple, deterministic heuristics (regex + keyword matching) to imitate
what the LLM returns, so the pipeline, database, dashboard and interview
scheduling can all be exercised end-to-end.

In production you flip AI_PROVIDER=anthropic and real Claude replaces this.
"""
import re

# A small vocabulary used to detect skills in resume text.
TECH_SKILLS = [
    "Python", "JavaScript", "TypeScript", "Java", "C++", "C#", "Go", "Ruby", "PHP",
    "SQL", "PostgreSQL", "MySQL", "MongoDB", "Redis", "React", "Angular", "Vue",
    "Node.js", "Django", "Flask", "FastAPI", "Spring", "Express",
    "AWS", "Azure", "GCP", "Docker", "Kubernetes", "Terraform", "Git",
    "TensorFlow", "PyTorch", "scikit-learn", "Pandas", "NumPy", "Spark",
    "Machine Learning", "Deep Learning", "NLP", "LLM", "Airflow", "Kafka",
    "REST", "GraphQL", "CI/CD", "Linux", "Tableau", "Power BI", "Excel",
]
SOFT_SKILLS = [
    "Communication", "Leadership", "Teamwork", "Problem Solving", "Collaboration",
    "Adaptability", "Time Management", "Mentoring", "Stakeholder Management",
]
LANGUAGES = ["English", "Hindi", "Spanish", "French", "German", "Mandarin", "Arabic"]


def _find(patterns, text):
    """Return skills from a list that appear in the text (case-insensitive)."""
    found = []
    low = text.lower()
    for item in patterns:
        if re.search(r"\b" + re.escape(item.lower()) + r"\b", low):
            found.append(item)
    return found


def parse_resume(text: str) -> dict:
    """Heuristic version of Step 3 (AI resume parsing)."""
    email = (re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", text) or [None])
    email = email.group(0) if email else None

    phone = re.search(r"(\+?\d[\d\s().-]{8,}\d)", text)
    phone = phone.group(1).strip() if phone else None

    linkedin = re.search(r"(https?://)?(www\.)?linkedin\.com/[^\s)]+", text, re.I)
    linkedin = linkedin.group(0) if linkedin else None

    # Name: assume the first non-empty line that isn't a heading/contact info.
    name = None
    for line in text.splitlines():
        s = line.strip()
        if s and "@" not in s and not re.search(r"\d", s) and len(s.split()) <= 5 \
                and s.lower() not in ("resume", "curriculum vitae", "cv"):
            name = s.title() if s.isupper() or s.islower() else s
            break

    # Experience: look for "X years".
    exp = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*years?", text, re.I)
    experience = float(exp.group(1)) if exp else None

    # Current role/company: first "Role at Company" or "Role, Company" pattern.
    role, company = None, None
    m = re.search(r"([A-Z][A-Za-z /]+?)\s+(?:at|@)\s+([A-Z][A-Za-z0-9 .&]+)", text)
    if m:
        role, company = m.group(1).strip(), m.group(2).strip()

    # Education: first line mentioning a degree keyword.
    education = None
    for line in text.splitlines():
        if re.search(r"\b(B\.?Tech|B\.?E|M\.?Tech|B\.?Sc|M\.?Sc|Bachelor|Master|Ph\.?D|MBA|MCA|BCA)\b",
                     line, re.I):
            education = line.strip()
            break

    return {
        "candidate_name": name,
        "email": email,
        "phone": phone,
        "location": _guess_location(text),
        "total_experience_years": experience,
        "current_role": role,
        "current_company": company,
        "education": education,
        "technical_skills": _find(TECH_SKILLS, text),
        "soft_skills": _find(SOFT_SKILLS, text) or ["Communication", "Teamwork"],
        "certifications": _guess_certifications(text),
        "languages": _find(LANGUAGES, text) or ["English"],
        "projects": _guess_projects(text),
        "linkedin": linkedin,
    }


def _guess_location(text):
    cities = ["Bangalore", "Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune",
              "Chennai", "Kolkata", "Gurgaon", "Noida", "Remote",
              "New York", "London", "San Francisco", "Berlin", "Toronto"]
    for c in cities:
        if re.search(r"\b" + re.escape(c) + r"\b", text, re.I):
            return c
    return None


def _guess_certifications(text):
    certs = []
    for m in re.finditer(r"(AWS Certified[\w ]*|Certified Kubernetes[\w ]*|"
                         r"PMP|Google Cloud[\w ]*Certified|Azure[\w ]*Certified|"
                         r"Scrum Master|TensorFlow Developer Certificate)", text, re.I):
        certs.append(m.group(1).strip())
    return list(dict.fromkeys(certs))  # dedupe, keep order


def _guess_projects(text):
    projects = []
    in_section = False
    for line in text.splitlines():
        if re.match(r"\s*projects?\s*:?\s*$", line, re.I):
            in_section = True
            continue
        if in_section:
            s = line.strip("-•* \t")
            if not s:
                continue
            if re.match(r"^(experience|education|skills|certification)", s, re.I):
                break
            if ":" in s:
                name, desc = s.split(":", 1)
                projects.append({"name": name.strip(), "description": desc.strip()})
            else:
                projects.append({"name": s[:60], "description": ""})
    return projects[:5]


def match(job_description: str, candidate: dict) -> dict:
    """Heuristic version of Step 4 (JD matching)."""
    jd_low = job_description.lower()
    # Which known tech skills does the JD ask for?
    required = [s for s in TECH_SKILLS if re.search(r"\b" + re.escape(s.lower()) + r"\b", jd_low)]
    cand_skills = set(s.lower() for s in candidate.get("technical_skills", []))

    matching = [s for s in required if s.lower() in cand_skills]
    missing = [s for s in required if s.lower() not in cand_skills]

    # Score = 70% skill coverage + 30% experience adequacy.
    skill_ratio = (len(matching) / len(required)) if required else 0.6
    exp = candidate.get("total_experience_years") or 0
    exp_req = _required_experience(job_description)
    exp_ratio = min(exp / exp_req, 1.0) if exp_req else 0.7
    score = round(100 * (0.7 * skill_ratio + 0.3 * exp_ratio))
    score = max(0, min(100, score))

    if score >= 80:
        rec = "Shortlist"
    elif score >= 60:
        rec = "Review"
    else:
        rec = "Reject"

    concerns = []
    if missing:
        concerns.append(f"Missing key skills: {', '.join(missing[:5])}.")
    if exp_req and exp < exp_req:
        concerns.append(f"Has {exp} yrs vs {exp_req} yrs required.")

    return {
        "match_score": score,
        "matching_skills": matching,
        "missing_skills": missing,
        "relevant_experience": (
            f"{exp} years as {candidate.get('current_role') or 'a professional'} "
            f"at {candidate.get('current_company') or 'previous companies'}."
        ),
        "potential_concerns": " ".join(concerns) or "None",
        "ai_summary": (
            f"{candidate.get('candidate_name') or 'Candidate'} matches "
            f"{len(matching)}/{max(len(required),1)} required skills with {exp} years of "
            f"experience. Overall fit score {score}/100 ({rec})."
        ),
        "recommendation": rec,
    }


def _required_experience(job_description):
    m = re.search(r"(\d+)\s*\+?\s*years?", job_description, re.I)
    return int(m.group(1)) if m else 0


def interview_questions(role, skills, missing) -> dict:
    """Heuristic version of the interview-question generator (bonus)."""
    skills = skills or ["your core stack"]
    top = skills[:2] if len(skills) >= 2 else skills + ["software engineering"]
    gap = (missing or ["a new technology"])[0]
    return {
        "questions": [
            f"Walk me through a challenging problem you solved using {top[0]}.",
            f"How do you ensure quality and performance when working with {top[-1]}?",
            "Describe your most impactful project — your role, decisions, and outcome.",
            "Tell me about a time you disagreed with a teammate. How did you resolve it?",
            f"You haven't listed {gap}. How would you get up to speed on it quickly?",
        ]
    }
