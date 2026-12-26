# Interview guide — NexGenCV AI

## 45-second explanation
NexGenCV is a resume-analysis and coaching workspace. It extracts text from PDF/DOCX, extracts known technical skills, evaluates six explicit weighted resume factors and compares skills with an optional job description. Gemini feedback is opt-in and separate from the local score. I used FastAPI, Python, Next.js and TypeScript. Users can inspect the breakdown and download a PDF report.

## Technical questions
- **ATS score:** six factors—keywords 20%, sections 20%, formatting 15%, skills 20%, experience 15%, projects 10%. It is a heuristic, not a hiring prediction.
- **Job match:** recognized skills in the JD are compared to extracted resume skills. No recognized requirements means no percentage, not 100%.
- **Gemini safety:** basic contact redaction, structured response validation, explicit opt-in, process-local limit of six model requests per minute. Local scoring still operates if Gemini is unavailable.
- **Files:** 5 MB limit, format validation, DOCX expansion cap, temporary files removed in finally. OCR requires local binaries.
- **Testing:** generated fictional DOCX fixture, keyword boundary tests, PDF report, quota and headers. Playwright checks three viewport widths and theme.
- **Deployment:** Vercel frontend calls Render backend through a server-configured rewrite. API keys are backend environment variables.

## Demo
Open the live app, upload a fictional resume, paste a JD with Python, SQL and Docker, run analysis, inspect target role coverage, view coaching only if opted in, download the report.

## Explain honestly
A heuristic cannot predict hiring. Basic redaction is not complete anonymization. Do not say the project has employers, customers or measured accuracy without evidence. Explain what you actually understand and practiced.
