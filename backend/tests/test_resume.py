import io
import unittest
from unittest.mock import AsyncMock, patch
from docx import Document
from fastapi.testclient import TestClient
from app.main import app
from app.services.gemini_feedback import Feedback
from app.services.resume_parser import ResumeParser

def sample():
    doc=Document()
    for line in ["Sample Candidate","Experience","Python Developer – Sample Company","Jun 2025 – Jul 2025","• Built REST APIs with FastAPI.","Skills","Python, FastAPI, PostgreSQL, Git","Projects","Document Assistant | RAG demo","Tech Stack: Python, FastAPI","• Parsed documents and built APIs.","Education","Bachelor of Computer Engineering"]:
        doc.add_paragraph(line)
    out=io.BytesIO()
    doc.save(out)
    return out.getvalue()

class ResumeTest(unittest.TestCase):
    def test_local_and_report(self):
        with TestClient(app) as c:
            self.assertEqual(c.post("/api/analyze",files={"file":("empty.pdf",b"")}).status_code,400)
            r=c.post("/api/analyze",files={"file":("sample.docx",sample())},data={"job_description":"Python, FastAPI, MongoDB"})
            self.assertEqual(r.status_code,200,r.text)
            body=r.json()
            self.assertEqual(body["gemini_status"],"not_requested")
            self.assertIn("Python",body["job_match"]["matched"])
            self.assertTrue(isinstance(body["ats_score"],int))
            report=c.post("/api/download-report",json=body)
            self.assertEqual(report.status_code,200,report.text[:200])
            self.assertTrue(report.content.startswith(b"%PDF"))
    def test_no_invented_dates(self):
        parser=ResumeParser()
        self.assertEqual(parser._estimate_duration_months("Jun 2025 – Jul 2025"),2)
        self.assertEqual(parser._estimate_duration_months("Unknown"),0)
        self.assertEqual(parser._extract_experience("Python skills", "").positions,[])
    def test_gemini_optional(self):
        provider=Feedback(summary="Test feedback",strengths=["Python"],improvements=["Clarify scope"],interview_questions=["Explain REST"])
        with patch("app.main.generate_feedback",new=AsyncMock(return_value=(provider,"gemini"))):
            with TestClient(app) as c:
                r=c.post("/api/analyze",files={"file":("sample.docx",sample())},data={"use_gemini":"true"})
                self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(r.json()["gemini_feedback"]["summary"],"Test feedback")
if __name__=="__main__": unittest.main()
