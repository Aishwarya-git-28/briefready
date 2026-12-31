"""FastAPI entrypoint for BriefReady.

Strictly stateless: no database writes and no logging of raw client requests.
"""

from __future__ import annotations

import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.pipeline import analyze_request
from app.schemas import AnalyzeRequest, AnalyzeResponse, HealthResponse

load_dotenv()


def _get_allowed_origins() -> list[str]:
    """Always include http://localhost:3000 plus comma-separated ALLOWED_ORIGINS."""
    origins: list[str] = ["http://localhost:3000"]
    raw_env = os.getenv("ALLOWED_ORIGINS", "")
    for item in raw_env.split(","):
        cleaned = item.strip()
        if cleaned and cleaned not in origins:
            origins.append(cleaned)
    return origins


app = FastAPI(
    title="BriefReady API",
    version="2.0.0",
    description=(
        "Stateless, evidence-grounded scope auditing API for Team Visionary Loop."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_get_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse, tags=["system"])
def health_check() -> HealthResponse:
    """Service health probe."""
    return HealthResponse()


@app.post("/api/analyze", response_model=AnalyzeResponse, tags=["analysis"])
def analyze_endpoint(payload: AnalyzeRequest) -> AnalyzeResponse:
    """Run the 3-stage BriefReady pipeline without storing or logging raw text."""
    return analyze_request(payload)
