# NexGenCV AI

Resume intelligence and coaching project built with Next.js, TypeScript, Tailwind CSS, FastAPI, Python and optional Gemini feedback.

[Open live app](https://nexgencv-ai.vercel.app/)

## Live screenshots

Light mode · live resume upload interface

![NexGenCV light mode](docs/screenshots/light.jpg)

Dark mode · same functional workspace

![NexGenCV dark mode](docs/screenshots/dark.jpg)

## Features

- Upload PDF or DOCX resumes up to 5 MB. Layout-sorted PyMuPDF parsing preserves text boxes and columns. OCR fallback for scanned PDFs when Tesseract and Poppler are installed.
- Local weighted ATS-style score, technical skills, candidate sections, issues and recommendations.
- Optional job description comparison: recognized technical skills matched and missing; the coverage percentage is not a hiring probability.
- Optional Gemini coaching feedback (strengths, improvements and interview questions), separately labeled. The feature requires an explicit user opt-in and a configured backend key; basic contact redaction is applied before sending resume text to Google.
- Downloadable local PDF analysis report with candidate and scoring information.
- Responsive frosted-glass dashboard with persisted light/dark preference, explicit loading/error states and report download.
- Process-local request and Gemini quota limits, declared body-size guard, report streaming size check and no-store API responses.

**The ATS score is a heuristic estimate, not an actual employer ATS result.** Project scoring averages distinct project quality (title, technology/method details, substantive contributions, action verbs, and stated quantitative evidence); it does not reward project count or treat live-demo/source links as projects. The parser does not verify resume claims. Section completeness treats certifications as optional supporting evidence, and keyword relevance is a broad domain heuristic with separate job-description skill coverage. Use only truthful achievements and skills. Extraction can be incomplete. Missing qualifications and dates are not fabricated. Gemini output should be reviewed before using it.

## Architecture

```mermaid
flowchart LR
  U[Next.js upload and optional job description] --> A[FastAPI]
  A --> P[PDF / DOCX / OCR]
  P --> S[Local skill extraction and weighted scoring]
  S --> D[Results dashboard]
  P --> G{Explicit Gemini opt-in?}
  G -->|Yes| R[Basic contact redaction]
  R --> L[Gemini feedback]
  L --> D
  D --> PDF[ReportLab PDF]
```

## Run locally

```bash
git clone https://github.com/Dhavalll18/NexGenCV-AI.git
cd NexGenCV-AI/backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

On Windows, use `.venv\Scripts\Activate.ps1`. OCR requires Tesseract and Poppler on the system.

In another terminal:

```bash
cd NexGenCV-AI/frontend
npm install
npm run dev
```

Open http://localhost:3000. API docs: http://localhost:8000/docs. Set `BACKEND_URL` on the Next.js server to route requests to another backend.

### Gemini configuration

Set `GEMINI_API_KEY` in the backend server environment and optionally `GEMINI_MODEL` to a model available for your key. Do not put keys in frontend code or commit them. If Gemini is unavailable or not requested, local scoring remains functional. The UI explains status and consent. Use sample or redacted resumes; basic redaction does not guarantee removal of all personal details.

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /health | Health check |
| POST | /api/analyze | Multipart resume, optional job_description, optional use_gemini |
| POST | /api/download-report | Generate PDF from analysis JSON |

## Tests

```bash
cd backend
python -m unittest discover -s tests -v
```

Tests exercise a generated DOCX resume, local analysis, job-skill matching, date handling, report creation and the Gemini response integration with a test stub. Live Google API calls require a valid key and are not part of these tests.

This project cleans up temporary files after analysis. Public hosting still requires independent security, privacy, request-rate and retention review. The portfolio deployment runs on Vercel with a Render backend. Free hosting may cold start. Limits are process-local, not distributed; a production deployment needs a gateway, monitoring and independent security review.

### Mobile browser checks

The Playwright suite checks 375 px, 390 px and 1366 px layouts, theme persistence, upload selection and file removal. Backend tests cover actual parsing and PDF creation.

```bash
cd frontend
npm install
npm install --no-save --package-lock=false @playwright/test
npx playwright install chromium
npm run build
npx playwright test
```
