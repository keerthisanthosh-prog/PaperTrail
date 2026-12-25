
"""PaperTrail FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import analysis, compare, gaps, papers, reports, settings as settings_api
from app.config import get_settings
from app.database import init_database

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_database()

    from app.models.paper import PaperStatus
    from app.repositories import store

    for p in store.list_papers():
        if p.status in {
            PaperStatus.UPLOADED,
            PaperStatus.EXTRACTING,
            PaperStatus.ANALYSING,
        }:
            store.update_paper_status(
                p.id,
                status=PaperStatus.FAILED,
                processing_stage="Interrupted",
                error_message="Processing was interrupted by a server restart. Click Retry to resume.",
            )

    logger.info("PaperTrail database initialized.")
    yield


def create_app() -> FastAPI:
    cfg = get_settings()

    app = FastAPI(
        title="PaperTrail API",
        description="Research Methodology Intelligence and Evidence Validation Platform",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        _: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("Unhandled server error: %s", exc)
        return JSONResponse(
            status_code=500,
            content={
                "detail": "An internal server error occurred. Please check backend logs."
            },
        )

    app.include_router(settings_api.router)
    app.include_router(papers.router)
    app.include_router(analysis.router)
    app.include_router(compare.router)
    app.include_router(gaps.router)
    app.include_router(reports.router)

    if not FRONTEND_DIR.is_dir():
        raise RuntimeError(
            f"Frontend build folder not found: {FRONTEND_DIR}"
        )

    app.mount(
        "/",
        StaticFiles(directory=str(FRONTEND_DIR), html=True),
        name="frontend",
    )

    return app


app = create_app()
