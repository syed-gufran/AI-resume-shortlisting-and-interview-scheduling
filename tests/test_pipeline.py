"""
Unit + integration tests (bonus).

Run with:  python -m pytest -q     (or)     python -m unittest -v

Covers: validation/cleaning, shortlisting thresholds, mock AI parsing/matching,
and a full end-to-end pipeline run in mock mode.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import validator, shortlist, mock_ai, extract   # noqa: E402


class TestValidator(unittest.TestCase):
    def test_dedupes_and_cleans_skills(self):
        parsed = {"technical_skills": ["Python", "python ", "SQL", "SQL", ""]}
        rec = validator.validate(parsed, {})
        self.assertEqual(rec["technical_skills"], ["Python", "SQL"])

    def test_missing_fields_get_safe_defaults(self):
        rec = validator.validate({}, {})
        self.assertEqual(rec["candidate_name"], "Unknown Candidate")
        self.assertEqual(rec["technical_skills"], [])
        self.assertIsNone(rec["email"])

    def test_experience_standardized_to_float(self):
        rec = validator.validate({"total_experience_years": "about 5 years"}, {})
        self.assertEqual(rec["experience_years"], 5.0)

    def test_invalid_email_and_phone_flagged(self):
        rec = validator.validate({"email": "not-an-email", "phone": "123"}, {})
        self.assertIn("invalid_or_missing_email", rec["data_quality"])
        self.assertIn("invalid_or_missing_phone", rec["data_quality"])

    def test_match_score_clamped(self):
        rec = validator.validate({}, {"match_score": 150})
        self.assertEqual(rec["match_score"], 100)


class TestShortlist(unittest.TestCase):
    def test_thresholds(self):
        self.assertEqual(shortlist.decide_status(95), "Shortlisted")
        self.assertEqual(shortlist.decide_status(70), "Manual Review")
        self.assertEqual(shortlist.decide_status(30), "Rejected")

    def test_missing_score_routes_to_review(self):
        self.assertEqual(shortlist.decide_status(None), "Manual Review")


class TestMockAI(unittest.TestCase):
    RESUME = (
        "Aisha Khan\naisha@example.com | +91 98765 43210\n"
        "Senior Engineer at FinCloud\n6 years experience\n"
        "Skills: Python, FastAPI, AWS, Docker, PostgreSQL, Machine Learning\n"
        "B.Tech in Computer Science"
    )

    def test_parses_core_fields(self):
        p = mock_ai.parse_resume(self.RESUME)
        self.assertEqual(p["email"], "aisha@example.com")
        self.assertIn("Python", p["technical_skills"])
        self.assertEqual(p["total_experience_years"], 6.0)

    def test_match_scores_strong_candidate_high(self):
        p = mock_ai.parse_resume(self.RESUME)
        jd = "Need Python, AWS, Docker, PostgreSQL, FastAPI. 4+ years."
        m = mock_ai.match(jd, p)
        self.assertGreaterEqual(m["match_score"], 80)
        self.assertEqual(m["recommendation"], "Shortlist")


class TestEndToEnd(unittest.TestCase):
    def test_pipeline_processes_sample_resume(self):
        # Import here so the DB is initialized fresh from config.
        from core import pipeline
        from core.config import config
        sample = Path(config.SAMPLE_DIR) / "aisha_khan.pdf"
        if not sample.exists():
            self.skipTest("sample resume missing")
        res = pipeline.process_resume(str(sample), filename="aisha_khan.pdf",
                                      auto_schedule=False)
        self.assertTrue(res["ok"], res.get("error"))
        self.assertIsNotNone(res["candidate_id"])
        self.assertIn(res["status"], ("Shortlisted", "Manual Review", "Rejected"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
