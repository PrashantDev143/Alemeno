from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import jobs
from app.database import engine, Base


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(
    title="Transaction Processing Pipeline",
    description="AI-powered financial transaction ingestion, cleaning, anomaly detection, and summarisation.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(jobs.router, prefix="/jobs", tags=["jobs"])


@app.get("/health", tags=["health"])
async def health():
    return {"status": "ok"}
