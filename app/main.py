"""Langusic backend API (FastAPI).

Run locally:  uvicorn app.main:app --reload --port 8080
"""
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import songs


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.http = httpx.AsyncClient(timeout=settings.http_timeout_seconds, follow_redirects=True)
    try:
        yield
    finally:
        await app.state.http.aclose()


app = FastAPI(title="Langusic API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

app.include_router(songs.router)


@app.get("/health")
async def health():
    settings = get_settings()
    return {"status": "ok", "youtubeSearchConfigured": bool(settings.youtube_api_key)}
