# NexGenCV AI | Resume Intelligence

A full-stack resume analysis project that turns PDF or DOCX files into structured candidate insights and downloadable reports. Built with FastAPI and Next.js.

## Features

- PDF and DOCX parsing, with OCR support for scanned PDFs.
- Weighted, heuristic ATS compatibility score with an explainable breakdown.
- Skill extraction, career-domain classification, project and experience extraction.
- Suggestions and keyword feedback for improving a resume.
- Downloadable PDF analysis report using ReportLab.

The score is an educational estimate, **not an actual employer ATS result or hiring prediction**. The current backend uses local parsing and heuristics, not an external LLM.

## Architecture

```mermaid
flowchart LR
    A[Next.js upload] --> B[FastAPI]
    B --> C[PDF / DOCX parser]
    C --> D[OCR fallback]
    C --> E[Skills + scoring + domain classifier]
    D --> E
    E --> F[Results dashboard]
    F --> G[ReportLab PDF]
```

| Layer | Technology |
| --- | --- |
| Frontend | Next.js, TypeScript, Tailwind CSS |
| Backend | Python 3.11, FastAPI, Pydantic |
| Document processing | PyMuPDF, pypdf, python-docx, Tesseract OCR |
| Reports | ReportLab |

## Run locally

```bash
git clone https://github.com/Dhavalll18/NexGenCV-AI.git
cd NexGenCV-AI/backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

On Windows, activate with `.venv\Scripts\activate`. OCR may require Tesseract and Poppler installed on the system.

In another terminal:

```bash
cd NexGenCV-AI/frontend
npm ci
npm run dev
```

Open http://localhost:3000 and API docs at http://localhost:8000/docs. The frontend rewrites API calls through `BACKEND_URL` (default http://localhost:8000).

## API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | /health | Health check |
| POST | /api/analyze | Multipart resume upload (PDF/DOCX, up to 5 MB) |
| POST | /api/download-report | Generate PDF from analysis JSON |

## Code map

- `backend/app/services/` — parsing, OCR, skill extraction, scoring, classification and reports.
- `backend/app/models/` — typed API response schemas.
- `frontend/src/components/` — upload and results dashboard.
- `frontend/src/services/api.ts` — API client.

Uploaded documents are processed using temporary files and cleanup in the request lifecycle. Use sample or redacted resumes for public demos; deployment-level logging, authentication and retention require separate review.

## Next steps

Add automated API tests, evaluate scoring on representative data, and improve robustness of scanned and multilingual documents.
