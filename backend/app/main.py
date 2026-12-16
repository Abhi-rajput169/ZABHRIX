
from fastapi import FastAPI
from app.api.v1.jobs import router as jobs_router

app = FastAPI(
    title="ZABHRIX API",
    description="AI-Powered Recruitment Automation Platform",
    version="1.0.0",
)

app.include_router(
    jobs_router,
    prefix="/api/v1/jobs",
    tags=["Jobs"],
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
