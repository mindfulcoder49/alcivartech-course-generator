from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import os

from app.core.config import settings
from app.core.database import init_db
from app.core.logging_config import setup_logging
from app.api import auth, courses, admin, eval as eval_api


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    await init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(courses.router, prefix="/api/v1/courses", tags=["courses"])
app.include_router(admin.router, prefix="/api/v1/admin", tags=["admin"])
app.include_router(eval_api.router, prefix="/api/v1/eval", tags=["eval"])


@app.get("/api/v1/health")
async def health():
    return {"status": "ok", "version": settings.app_version}


# Serve compiled frontend in single-machine mode.
# FRONTEND_DIST_PATH env var overrides the default (set in Dockerfile.single).
# Fallback resolves correctly for local dev (uvicorn run from backend/).
_default_dist = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist")
)
frontend_dist = os.environ.get("FRONTEND_DIST_PATH", _default_dist)
_dist_path = Path(frontend_dist)

if _dist_path.is_dir():
    # Serve Vite's hashed asset bundle under /assets (JS, CSS, images).
    _assets = _dist_path / "assets"
    if _assets.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_assets)), name="assets")

    # SPA catch-all: serve the exact file if it exists (favicon, robots.txt, …),
    # otherwise always return index.html so Vue Router handles the path.
    # This must be registered AFTER all API routes.
    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        target = _dist_path / full_path
        if target.is_file():
            return FileResponse(target)
        index = _dist_path / "index.html"
        if index.is_file():
            return FileResponse(index)
        raise HTTPException(status_code=404, detail="Not found")
