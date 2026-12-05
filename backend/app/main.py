"""AuraRupee FastAPI application entry point."""

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.database.connection import init_db
from app.routers.ai_engine import router as ai_router
from app.routers.budgets import router as budgets_router
from app.routers.flexifi import router as flexifi_router
from app.routers.quests import router as quests_router
from app.routers.spend_bosses import router as spend_bosses_router
from app.routers.spendsense import router as spendsense_router
from app.routers.transactions import router as transactions_router
from app.routers.world import router as world_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("aurarupee")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: initialize database on startup."""
    logger.info("Starting %s v%s", settings.APP_TITLE, settings.APP_VERSION)
    await init_db()
    logger.info("Database initialized")
    yield


app = FastAPI(
    title=settings.APP_TITLE,
    version=settings.APP_VERSION,
    description="Backend for AuraRupee - a gamified financial management app for college students.",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Configure CORS for the frontend. Tighten allow_origins in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(transactions_router)
app.include_router(budgets_router)
app.include_router(spendsense_router)
app.include_router(flexifi_router)
app.include_router(quests_router)
app.include_router(spend_bosses_router)
app.include_router(world_router)
app.include_router(ai_router)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Centralized error handling for unexpected exceptions."""
    logger.exception("Unhandled error at %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "message": "Internal server error",
        },
    )


@app.get("/api/v1/health", tags=["health"])
async def health():
    """Health check endpoint.

    Returns:
        A dict with status, application name, and version.
    """
    return {
        "status": "success",
        "application": "AuraRupee",
        "version": settings.APP_VERSION,
    }


def _resolve_frontend_dist() -> Path | None:
    """Locate the built frontend dist directory if available."""
    env_dir = os.environ.get("AURARUPEE_STATIC_DIR")
    current = Path(__file__).resolve()
    candidates = [
        Path(env_dir) if env_dir else None,
        current.parents[1] / "static",
        current.parents[2] / "frontend" / "AuraRupee" / "dist",
    ]
    for candidate in candidates:
        if candidate and (candidate / "index.html").is_file():
            return candidate
    return None


_FRONTEND_DIST = _resolve_frontend_dist()
if _FRONTEND_DIST is not None:
    _assets_dir = _FRONTEND_DIST / "assets"
    if _assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="frontend-assets")

    _src_assets_dir = _FRONTEND_DIST / "src" / "assets"
    if _src_assets_dir.is_dir():
        app.mount("/src/assets", StaticFiles(directory=str(_src_assets_dir)), name="frontend-src-assets")

    @app.get("/", include_in_schema=False)
    async def serve_spa_root():
        return FileResponse(_FRONTEND_DIST / "index.html")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa_fallback(full_path: str):
        if full_path.startswith("api/") or full_path in ("docs", "redoc", "openapi.json"):
            raise HTTPException(status_code=404, detail="Not Found")
        candidate = (_FRONTEND_DIST / full_path).resolve()
        if str(candidate).startswith(str(_FRONTEND_DIST.resolve())) and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_FRONTEND_DIST / "index.html")
