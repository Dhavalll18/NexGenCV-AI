"""Regression tests for project parsing and evidence-based resume scoring."""
import unittest
from app.models.schemas import CandidateInfo, Project
from app.services.resume_parser import ResumeParser
from app.services.ats_scorer import ATSScorer


class ScoringRegressionTests(unittest.TestCase):
    def setUp(self):
        self.parser = ResumeParser()
        self.scorer = ATSScorer()

    def test_link_metadata_does_not_create_projects(self):
        content = """Support AI | Customer Support Platform
Tech Stack: Python, FastAPI, PostgreSQL
Live Demo | Source Code
• Built a document processing pipeline for 4 formats.
• Implemented hybrid full-text and vector search for product policies.
• Tested 10 queries in an isolated synthetic retrieval evaluation.
Resume AI | Resume Analysis Platform
Tech Stack: Python, Next.js, TypeScript
Live Link: https://example.test | Source Code: https://example.test/repo
• Built a resume parsing service with file validation.
• Developed PDF report generation for analysis results.
• Tested 3 screen sizes using automated browser tests."""
        projects = self.parser._extract_projects(content, content)
        self.assertEqual([p.title for p in projects], [
            "Support AI | Customer Support Platform", "Resume AI | Resume Analysis Platform"
        ])
        self.assertTrue(all(p.impact for p in projects))
        self.assertEqual(self.scorer._calculate_project_score(projects), 100)

    def test_wrapped_bullets_count_once_and_year_is_not_impact(self):
        content = """Resume Tool
Tech Stack: Python, FastAPI, Python
• Developed a resume parser and exported
  detailed documents in 2026 for local use."""
        project, = self.parser._extract_projects(content, content)
        self.assertEqual(len(project.technologies), 2)
        self.assertIsNone(project.impact)
        self.assertNotIn("\n", project.description)
        self.assertLess(project.score, 80)

    def test_plain_title_and_following_tech_stack_split(self):
        text = """One
Tech Stack: Python
• Built a document processor for uploaded files.
Two
Tech Stack: JavaScript
• Created a responsive frontend for mobile devices."""
        self.assertEqual([p.title for p in self.parser._extract_projects(text, text)], ["One", "Two"])

    def test_duplicate_project_does_not_inflate_score(self):
        p = Project(title="Single project", score=92)
        self.assertEqual(self.scorer._calculate_project_score([p]), 92)
        self.assertEqual(self.scorer._calculate_project_score([p, p, p]), 92)
        self.assertEqual(self.scorer._calculate_project_score([p, Project(title="Weak", score=40)]), 66)

    def test_certification_not_required(self):
        sections = {k: "Meaningful section content for the resume." for k in
                    ("experience", "education", "skills", "summary", "projects")}
        candidate = CandidateInfo(email="person@example.test", phone="1234567890")
        self.assertEqual(self.scorer._calculate_section_score(sections, candidate), 100)
        sections["certifications"] = "A genuine relevant certificate with issuer and date."
        self.assertEqual(self.scorer._calculate_section_score(sections, candidate), 100)
        del sections["projects"]
        self.assertEqual(self.scorer._calculate_section_score(sections, candidate), 100)

    def test_missing_core_section_still_penalized(self):
        sections = {k: "Meaningful section content for the resume." for k in
                    ("education", "skills", "summary", "projects")}
        self.assertEqual(self.scorer._calculate_section_score(sections, CandidateInfo(email="a@example.test", phone="1234567890")), 80)

    def test_keyword_boundary_and_action_verb_variety(self):
        scorer = self.scorer
        self.assertFalse(scorer._has_keyword("capital", "api"))
        weak = scorer._calculate_keyword_score("api performance", "Software / IT")
        stronger = scorer._calculate_keyword_score(
            "architected automated deployed developed designed api performance", "Software / IT"
        )
        self.assertGreater(stronger, weak)
        self.assertLessEqual(stronger, 100)


if __name__ == "__main__":
    unittest.main()
