
"""PaperTrail FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

from app.api import analysis, compare, gaps, papers, reports, settings as settings_api
from app.config import get_settings
from app.database import init_database

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_database()
    # Recover any papers left in-flight if the server was restarted mid-analysis
    from app.models.paper import PaperStatus
    from app.repositories import store

    for p in store.list_papers():
        if p.status in {PaperStatus.UPLOADED, PaperStatus.EXTRACTING, PaperStatus.ANALYSING}:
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

    @app.get("/", response_class=HTMLResponse)
    async def home():
        return """
        <html>
            <head>
                <title>PaperTrail</title>
                <style>
                    body {
                        background: #111827;
                        color: white;
                        font-family: Arial, sans-serif;
                        text-align: center;
                        padding-top: 120px;
                    }
                    h1 { font-size: 42px; }
                    p { color: #cbd5e1; }
                    .status {
                        color: #4ade80;
                        font-weight: bold;
                    }
                    a { color: #93c5fd; }
                </style>
            </head>
            <body>
                <h1>PaperTrail</h1>
                <p>Research Methodology Intelligence Platform</p>
                <p class="status">● API is running</p>
                <p><a href="/docs">Explore API Documentation</a></p>
            </body>
        </html>
        """

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server error: %s", exc)
        return JSONResponse(
            status_code=500,
            content={"detail": "An internal server error occurred. Please check backend logs."},
        )

    app.include_router(settings_api.router)
    app.include_router(papers.router)
    app.include_router(analysis.router)
    app.include_router(compare.router)
    app.include_router(gaps.router)
    app.include_router(reports.router)

    return app


app = create_app()
