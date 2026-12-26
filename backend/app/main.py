"""
NexGenCV AI - FastAPI Engine Entry Point
AI Powered Resume Intelligence Platform Backend API
"""
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
import os
import logging
import tempfile
import time
from collections import deque
from threading import Lock
from app.limits import SlidingLimit, add_security
from typing import Optional

from app.services.resume_parser import ResumeParser
from app.services.ats_scorer import ATSScorer
from app.services.skill_extractor import SkillExtractor
from app.services.domain_classifier import DomainClassifier
from app.services.report_generator import ReportGenerator
from app.models.schemas import AnalysisResponse
from app.services.gemini_feedback import generate_feedback, match_skills
from starlette.concurrency import run_in_threadpool
from zipfile import ZipFile
from io import BytesIO

app = FastAPI(
    title="NexGenCV AI API",
    description="AI Powered Resume Intelligence Platform Engine",
    version="1.0.0"
)

# Public API: do not enable credentialed requests with wildcard origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize core services
resume_parser = ResumeParser()
ats_scorer = ATSScorer()
skill_extractor = SkillExtractor()
domain_classifier = DomainClassifier()
report_generator = ReportGenerator()

logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB Limit
ALLOWED_EXTENSIONS = {".pdf", ".docx"}
analysis_limit = SlidingLimit(30)
report_limit = SlidingLimit(30)
add_security(app, MAX_FILE_SIZE + 512 * 1024)
# Protect the shared public Gemini quota; local analysis remains available.
_gemini_attempts = deque()
_gemini_lock = Lock()
def allow_gemini():
    now = time.monotonic()
    with _gemini_lock:
        while _gemini_attempts and now - _gemini_attempts[0] >= 60:
            _gemini_attempts.popleft()
        if len(_gemini_attempts) >= 6:
            return False
        _gemini_attempts.append(now)
        return True


@app.get("/")
async def root():
    return {
        "platform": "NexGenCV AI",
        "version": "1.0.0",
        "status": "online"
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "NexGenCV AI Engine"}


@app.post("/api/analyze", response_model=AnalysisResponse)
async def analyze_resume(file: UploadFile = File(...), job_description: str = Form("", max_length=6000), use_gemini: bool = Form(False)):
    """
    Analyze uploaded resume file (PDF/DOCX) and generate ATS score, skill matrix, and insights.
    """
    analysis_limit.check()
    # 1. Validate file extension
    file_ext = os.path.splitext(file.filename or "")[1].lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{file_ext}'. Allowed formats: {', '.join(ALLOWED_EXTENSIONS)}"
        )
    
    # 2. Read file content
    content = await file.read(MAX_FILE_SIZE + 1)
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    
    # 3. Validate file size
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail="File size exceeds the 5MB maximum limit."
        )
    
    if file_ext == ".docx":
        try:
            with ZipFile(BytesIO(content)) as archive:
                if sum(item.file_size for item in archive.infolist()) > 30_000_000:
                    raise ValueError("Expanded size limit")
        except Exception:
            raise HTTPException(400, "Invalid or excessively large DOCX file.")
    elif not content.startswith(b"%PDF"):
        raise HTTPException(400, "Invalid PDF file.")
    tmp_path = None
    try:
        # Create temp file safely
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as tmp_file:
            tmp_file.write(content)
            tmp_path = tmp_file.name
        
        # 4. Parse resume text
        parsed_data = await run_in_threadpool(resume_parser.parse, tmp_path, file_ext)
        if not parsed_data["raw_text"].strip():
            raise HTTPException(422, "No readable resume text found. Try a text-based PDF or DOCX.")
        parsing_method = parsed_data.get("parsing_method", "standard")
        ocr_confidence = parsed_data.get("ocr_confidence")
        
        # 5. Extract skill matrix
        skills_data = skill_extractor.extract(parsed_data["raw_text"])
        
        # 6. Classify target job domain
        domain_data = domain_classifier.classify(parsed_data["raw_text"], skills_data)
        
        # 7. Calculate ATS compatibility score
        ats_analysis = ats_scorer.calculate_score(
            parsed_data, 
            skills_data, 
            domain_data,
            parsing_method=parsing_method,
            ocr_confidence=ocr_confidence
        )
        
        job_match = match_skills(skills_data, skill_extractor.extract(job_description)) if job_description.strip() else None
        feedback, gemini_status = None, "not_requested"
        if use_gemini:
            if not allow_gemini():
                gemini_status = "rate_limited"
            else:
                feedback, gemini_status = await generate_feedback(parsed_data["raw_text"], job_description, parsed_data["candidate"])
        # Build response schema
        response = AnalysisResponse(
            success=True,
            candidate=parsed_data["candidate"],
            ats_score=ats_analysis["score"],
            score_breakdown=ats_analysis["breakdown"],
            score_category=ats_analysis["category"],
            domain=domain_data,
            skills=skills_data,
            projects=parsed_data["projects"],
            experience=parsed_data["experience"],
            education=parsed_data["education"],
            issues=ats_analysis["issues"],
            suggestions=ats_analysis["suggestions"],
            keywords_analysis=ats_analysis["keywords_analysis"],
            parsing_method=parsing_method,
            ocr_confidence=ocr_confidence,
            job_match=job_match,
            gemini_status=gemini_status,
            gemini_feedback=feedback.model_dump() if feedback else None
        )
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Resume processing failed")
        raise HTTPException(status_code=500, detail="Unable to process the resume.") from e
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except Exception:
                pass


@app.post("/api/download-report")
async def download_report(request: Request):
    """
    Generate downloadable PDF report from analysis results.
    """
    try:
        report_limit.check()
        raw = bytearray()
        async for chunk in request.stream():
            if len(raw) + len(chunk) > 1_000_000:
                raise HTTPException(413, "Report payload exceeds 1 MB.")
            raw.extend(chunk)
        analysis_data = AnalysisResponse.model_validate_json(raw).model_dump()
        pdf_bytes = await run_in_threadpool(report_generator.generate_pdf, analysis_data)
        
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": "attachment; filename=NexGenCV-Analysis-Report.pdf"
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Report generation failed")
        raise HTTPException(status_code=500, detail="Unable to generate the report.") from e


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
