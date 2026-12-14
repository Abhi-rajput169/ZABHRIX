
from fastapi import FastAPI

app = FastAPI(
    title="ZABHRIX API",
    description="AI-Powered Recruitment Automation Platform",
    version="1.0.0",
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
