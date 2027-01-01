# ZABHRIX — AI-Powered Recruitment Automation & Talent Intelligence Platform

ZABHRIX is a production-oriented, multi-tenant SaaS recruitment platform built with **FastAPI**, **PostgreSQL 17**, **SQLAlchemy 2.x**, **Alembic**, **React + Vite + Tailwind CSS**, and a pluggable **Gemini / OpenAI** AI engine.

It automates the full hiring lifecycle — from job publishing and bulk resume parsing to explainable candidate matching, structured hiring pipelines, and **live adaptive AI video-call interviews with recording and assessment reports**.

> **Human-in-the-loop principle:** AI in ZABHRIX is designed strictly for **decision-support**. Every assessment includes evidence snippets, uncertainty notes, and review disclaimers — human recruiters always retain final hiring authority.

---

## Core Features

### Recruiter Portal (`/recruiter`)
* **Multi-Tenant Workspaces & RBAC:** Register organizations, invite team members (`ADMIN`, `RECRUITER`, `HIRING_MANAGER`), and switch workspaces safely via live-verified memberships.
* **Job Lifecycle Management:** Create jobs with structured requirements (`SKILL`, `EXPERIENCE`, `EDUCATION`, `CERTIFICATION`, `OTHER`), and transition through `DRAFT → PUBLISHED → PAUSED → CLOSED`.
* **Secure Bulk Resume Intake:** Upload up to 25 PDF/DOCX resumes at once with extension, MIME type, and file-signature (magic byte / DOCX ZIP structure) validation, SHA-256 deduplication per organization, random stored filenames, path-traversal protection, and orphan-file cleanup on failure.
* **Hyperlink-Aware Parsing:** Extracts text from PDFs (PyMuPDF) and DOCX paragraphs/tables/headers/footers (`python-docx`), plus hidden clickable hyperlinks (`page.get_links()` and DOCX XML external relationships) such as LinkedIn URLs and `mailto:` links.
* **Structured Resume Intelligence:** Extracts name, email, phone, location, LinkedIn, summary, skills, experience, education, and certifications with confidence scores and notes using **Gemini / OpenAI** (with an automatic offline rule-based fallback). Recruiters can review, correct, and **human-verify** records (syncing verified contact info to the candidate profile without letting re-parses overwrite human edits).
* **Explainable Candidate Matching:** Deterministic weighted scoring (`0–100`) across mandatory requirements (60%), optional requirements (20%), experience (10%), and education/certifications (10%) — dynamically re-normalized per job — quoting exact **evidence snippets** from resumes, listing missing mandatory skills, and optionally enriching recruiter summaries via AI.
* **Hiring Pipeline:** Filter applicants by stage, view pipeline counts, and move candidates through enforced transitions (`NEW`, `UNDER_REVIEW`, `SHORTLISTED`, `INTERVIEW`, `REJECTED`, `HIRED`, `WITHDRAWN`).
* **Adaptive AI Video Interviews & Playback:** Create `VIDEO_CALL` or `TEXT` interviews tailored to job requirements and candidate skill gaps, stream recorded `.webm` videos securely inside the workspace, and inspect structured Assessment Reports (`STRONG_ADVANCE`, `ADVANCE`, `HOLD`, `DO_NOT_ADVANCE`, strengths, gaps, follow-up probes, and per-question scores).

### Candidate Portal (`/portal` & `/jobs`)
* **Public Job Discovery:** Search published, non-expired openings across organizations and filter by workplace type (`ONSITE`, `HYBRID`, `REMOTE`).
* **Direct Application:** Apply with optional PDF/DOCX resume upload (auto-parsed and deduplicated safely within the hiring organization).
* **Application Tracking:** Monitor application status live and withdraw eligible applications anytime.
* **Live AI Video Interview Room (`/portal/interviews/:id`):**
  * Explicit camera, microphone, and recording **consent lobby** before joining.
  * Live webcam & microphone preview with `REC` indicator and timer.
  * Full session recorded in-browser via `MediaRecorder` (`video/webm`) and uploaded privately.
  * AI interviewer speaks questions aloud (`speechSynthesis`), transcribes spoken answers live (`SpeechRecognition`, with editable transcript fallback), and asks **adaptive follow-up questions** turn-by-turn based on what the candidate just said.

---

## Technology Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, Uvicorn |
| Database & ORM | PostgreSQL 17, SQLAlchemy 2.x, Psycopg 3, Alembic |
| Validation & Config | Pydantic v2, Pydantic Settings, `email-validator` |
| Auth & Security | PyJWT (Bearer tokens), `pwdlib[argon2]` |
| Resume Parsing | PyMuPDF (`pymupdf`), `python-docx` |
| AI Engine | `openai` Python SDK (auto-configured for **Gemini** free tier via OpenAI-compatible URL, **OpenAI**, or **offline** fallback) |
| Frontend | React 19, Vite 6, Tailwind CSS v4, React Router 7, Lucide Icons |
| Browser Media | `getUserMedia`, `MediaRecorder`, `SpeechRecognition`, `speechSynthesis` |
| Package Managers | UV (backend), npm (frontend) |
| Local Containers | Docker + Docker Compose (PostgreSQL 17) |
| Testing | `pytest`, `httpx` / `httpx2` (rolled-back PostgreSQL transactions) |

---

## Project Structure

```text
ZABHRIX/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── dependencies.py          # JWT auth, live membership check, RBAC
│   │   │   └── v1/
│   │   │       ├── auth.py              # Register, login, switch org, members
│   │   │       ├── jobs.py              # Job CRUD & status lifecycle
│   │   │       ├── candidates.py        # Bulk upload, download, parse, verify
│   │   │       ├── applications.py      # Pipeline summary & status transitions
│   │   │       ├── assessments.py       # Explainable candidate matching
│   │   │       ├── interviews.py        # Adaptive AI video/text interviews & recording
│   │   │       └── candidate_portal.py  # Public jobs, apply, track, withdraw
│   │   ├── core/
│   │   │   ├── config.py                # Pydantic Settings (env config)
│   │   │   └── security.py              # Argon2 hashing & PyJWT helpers
│   │   ├── db/
│   │   │   ├── session.py               # SQLAlchemy engine & SessionLocal
│   │   │   └── dependencies.py          # get_db() dependency
│   │   ├── models/                      # 11 SQLAlchemy models (registered in __init__.py)
│   │   ├── schemas/                     # Pydantic v2 request/response schemas
│   │   ├── services/                    # Business logic, AI client, parsing, storage
│   │   └── main.py                      # FastAPI app, CORS, router mounting
│   ├── migrations/versions/             # 7 Alembic migrations (head: 869de681b094)
│   ├── tests/                           # Automated pytest suite (11 tests)
│   ├── .env.example
│   ├── alembic.ini
│   ├── pyproject.toml
│   └── uv.lock
├── frontend/
│   ├── src/
│   │   ├── components/                  # Layouts, ProtectedRoute, shared UI kit
│   │   ├── context/AuthContext.jsx      # Global JWT auth & org state
│   │   ├── lib/                         # API fetch/blob wrappers & formatters
│   │   └── pages/
│   │       ├── LandingPage.jsx
│   │       ├── LoginPage.jsx
│   │       ├── RegisterPage.jsx
│   │       ├── JobBoardPage.jsx
│   │       ├── JobDetailPage.jsx
│   │       ├── CandidatePortalPage.jsx
│   │       ├── VideoInterviewRoomPage.jsx
│   │       └── recruiter/               # Dashboard, Jobs, Workspace, Candidates, Team
│   ├── .env.example
│   ├── package.json
│   └── vite.config.js                   # Dev proxy /api -> http://127.0.0.1:8000
├── docker-compose.yml                   # PostgreSQL 17 container
├── .gitignore
└── README.md
```

---

## Database Schema & Migrations

All tables are managed with Alembic under `backend/migrations/versions/`:

| # | Revision | Tables / Changes |
|---|---|---|
| 1 | `c05744e2cfbe` | `organizations`, `users`, `organization_members` |
| 2 | `77d4d0aec54f` | `jobs`, `job_requirements` |
| 3 | `c4ffa1c96ad8` | `candidates`, `candidate_resumes`, `job_applications` |
| 4 | `f992d93cdca0` | `resume_parsed_data` (JSONB structured extraction + verification) |
| 5 | `6dd2e07f996c` | `candidate_match_assessments` + `candidates.user_id` link |
| 6 | `20ee8cc67c61` | `ai_interviews`, `ai_interview_questions` |
| 7 | `869de681b094` | `mode`, `max_questions`, consent & recording metadata on `ai_interviews` (`head`) |

---

## API Overview

Base prefix: `/api/v1` (interactive docs at `http://127.0.0.1:8000/docs`).

| Router | Endpoints |
|---|---|
| **Auth** (`/auth`) | `POST /register-organization`, `POST /register-candidate`, `POST /login`, `POST /switch-organization`, `GET /me`, `GET /members`, `POST /members` |
| **Jobs** (`/jobs`) | `POST /`, `GET /`, `GET /{job_id}`, `PATCH /{job_id}`, `PATCH /{job_id}/publish`, `PATCH /{job_id}/pause`, `PATCH /{job_id}/close` |
| **Candidates** (`/candidates`) | `POST /jobs/{job_id}/resumes/bulk-upload`, `GET /jobs/{job_id}/applications`, `GET /`, `GET /{candidate_id}`, `GET /{candidate_id}/resumes`, `GET /resumes/{resume_id}`, `GET /resumes/{resume_id}/download`, `POST /resumes/{resume_id}/parse`, `GET` & `PATCH /resumes/{resume_id}/parsed-data` |
| **Applications** (`/applications`) | `GET /jobs/{job_id}`, `GET /jobs/{job_id}/pipeline`, `GET /{application_id}`, `PATCH /{application_id}/status`, `POST /{application_id}/shortlist`, `POST /{application_id}/reject` |
| **Assessments** (`/assessments`) | `POST /jobs/{job_id}/candidates/{candidate_id}/evaluate`, `POST /jobs/{job_id}/evaluate-all`, `GET /jobs/{job_id}`, `GET /{assessment_id}` |
| **AI Interviews** (`/interviews`) | `POST /`, `GET /`, `GET /{interview_id}`, `POST /{interview_id}/evaluate`, `GET /my`, `GET /my/{interview_id}`, `POST /{interview_id}/start`, `POST /{interview_id}/next-turn`, `POST /{interview_id}/submit`, `POST` & `GET /{interview_id}/recording` |
| **Candidate Portal** (`/portal`) | `GET /jobs`, `GET /jobs/{job_id}`, `POST /jobs/{job_id}/apply`, `GET /applications`, `PATCH /applications/{application_id}/withdraw` |

---

## Local Setup (Windows PowerShell)

### Prerequisites
* **Python 3.12** & **UV**
* **Node.js 18+** & **npm**
* **Docker Desktop** (for PostgreSQL 17)
* Optional: free **Gemini API key** from Google AI Studio (or **OpenAI API key**). Without any key, ZABHRIX still runs using its offline deterministic fallbacks.

### 1. Start PostgreSQL
From the repository root (`ZABHRIX/`), ensure `.env` contains `DB_PASSWORD`, then run:

```powershell
docker compose up -d
```

### 2. Configure & Run Backend
Copy `backend/.env.example` to `backend/.env` and set your values:

```env
DATABASE_URL=postgresql+psycopg://zabrix_user:YOUR_PASSWORD@localhost:5432/zabrix_db
APP_ENV=development
JWT_SECRET_KEY=REPLACE_WITH_A_STRONG_32_PLUS_CHAR_SECRET
AI_PROVIDER=auto
GEMINI_API_KEY=YOUR_GEMINI_KEY_OPTIONAL
GEMINI_MODEL=gemini-3.5-flash-lite
```

*(Never commit `.env` files or paste API keys into source control.)*

Install dependencies, apply migrations, and start FastAPI:

```powershell
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

Backend runs at `http://127.0.0.1:8000` (Swagger UI at `/docs`).

### 3. Run Frontend
In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open **`http://localhost:5173`** (Vite automatically proxies `/api` requests to FastAPI on port `8000`).

---

## End-to-End Testing (Dual Window)

Because `localStorage` is isolated between Normal and Incognito windows, you can test both portals side-by-side:

1. **Normal window (Recruiter):** Register a company at `/register?mode=org`, create a job (leave closing date blank or in the future), and click **`Publish Job`**.
2. **Incognito window (Candidate):** Register with a **different email** at `/register?mode=candidate`, click **`Explore Open Jobs`** (`/jobs`), apply with a PDF/DOCX resume.
3. **Normal window (Recruiter):** Refresh Job Workspace → check **Pipeline**, click **`Evaluate All`** → check **AI Matching**, then open **AI Interviews**, select `Video Call`, and click **`Generate AI Interview`**.
4. **Incognito window (Candidate):** Refresh `/portal` → click **`Join Video Interview`** (use Chrome or Edge for best live `SpeechRecognition`), accept recording consent, answer aloud, and click **`Next Question`** to watch adaptive follow-ups. End the call to upload the `.webm` recording.
5. **Normal window (Recruiter):** Refresh **AI Interviews** and click **`Play Recording`** beside the AI Assessment Report.

---

## Automated Tests

```powershell
cd backend
uv run pytest -v
```

Tests run inside **rolled-back PostgreSQL transactions** (`join_transaction_mode="create_savepoint"`) with temporary upload directories and `AI_PROVIDER=offline` — leaving zero test data or files behind and consuming zero AI quota.

Latest verified run: **`11 passed`**.

Frontend production build check:

```powershell
cd frontend
npm run build
```

---

## Security & Architecture Highlights
* **Strict Tenant Isolation:** Every recruiter query filters by the verified JWT's `organization_id` (and joins `Candidate` for resumes/hash deduplication). Live `OrganizationMember` checks ensure removed users lose access immediately.
* **No Internal Path Leaks:** `storage_path`, `stored_filename`, `file_hash`, and `recording_storage_path` are never returned in API JSON responses.
* **Validated File Uploads & Downloads:** Extension, MIME type, and container/magic-byte validation for PDF, DOCX, WebM, and MP4; downloads return `X-Content-Type-Options: nosniff`; uploaded files live in `backend/storage/` (gitignored).
* **Safe Production Guard:** `config.py` rejects weak/default `JWT_SECRET_KEY` values when `APP_ENV=production`.
* **Consent-First Recording:** Webcam and microphone streams are requested only after explicit candidate consent, and all tracks stop cleanly when leaving the room.

---

## Planned Next Steps
* **Background Processing:** Celery + Redis workers for async bulk resume parsing and AI jobs.
* **Cloud Storage:** AWS S3 storage adapter replacing local `backend/storage/`.
* **Model Tracking:** MLflow tracking for prompts, parser versions, and matching evaluation metrics.
* **Deployment:** Full Docker Compose stack (PostgreSQL, Redis, backend, frontend) and cloud hosting config.
