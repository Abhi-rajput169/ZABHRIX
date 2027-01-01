from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.applications import router as applications_router
from app.api.v1.assessments import router as assessments_router
from app.api.v1.auth import router as auth_router
from app.api.v1.candidate_portal import router as candidate_portal_router
from app.api.v1.candidates import router as candidates_router
from app.api.v1.interviews import router as interviews_router
from app.api.v1.jobs import router as jobs_router
from app.core.config import settings


app = FastAPI(
    title="ZABHRIX API",
    description="AI-Powered Recruitment Automation Platform",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(
    auth_router,
    prefix="/api/v1/auth",
    tags=["Auth"],
)

app.include_router(
    jobs_router,
    prefix="/api/v1/jobs",
    tags=["Jobs"],
)

app.include_router(
    candidates_router,
    prefix="/api/v1/candidates",
    tags=["Candidates"],
)

app.include_router(
    applications_router,
    prefix="/api/v1/applications",
    tags=["Applications"],
)

app.include_router(
    assessments_router,
    prefix="/api/v1/assessments",
    tags=["Assessments"],
)

app.include_router(
    interviews_router,
    prefix="/api/v1/interviews",
    tags=["AI Interviews"],
)

app.include_router(
    candidate_portal_router,
    prefix="/api/v1/portal",
    tags=["Candidate Portal"],
)


@app.get("/")
async def root():
    return {
        "message": "Welcome to ZABHRIX API",
        "status": "running",
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "zabrix-backend",
    }
