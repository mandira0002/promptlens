from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import dashboard
from app.api import runs, suites
from app.database import init_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="PromptLens API",
    description="Benchmark cloud LLMs against small on-device models on quality, latency and cost.",
    version="0.1.0",
    lifespan=lifespan,
)
app.include_router(suites.router)
app.include_router(runs.router)
app.include_router(dashboard.router)


@app.get("/")
def root():
    return {"message": "Welcome to PromptLens!", "docs": "/docs", "dashboard": "/dashboard"}
