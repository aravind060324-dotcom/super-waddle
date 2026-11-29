"""FastAPI entrypoint — foundations, Phase 2 gate, Phase 3 ask, deploy serving."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.config import get_settings
from app.guards.pipeline import gate_message
from app.logging_filter import install_pii_log_filter
from app.rag.pipeline import ask
from app.schemas.ask import AskRequest, AskResponse
from app.schemas.gate import GateRequest, GateResponse
from app.schemas.response import HealthResponse, HealthServices

logger = logging.getLogger(__name__)


def _configure_logging() -> None:
    if not logging.getLogger().handlers:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        )


def _health_payload() -> tuple[dict[str, Any], int]:
    """Always HTTP 200 so Railway/Render healthchecks do not 502 the service."""
    settings = get_settings()
    services = HealthServices(
        api="ok",
        llm=settings.llm_status(),
        index=settings.index_status(),
        embeddings=settings.embedding_status(),
    )
    overall = "ok"

    if services.index in {"missing", "empty"}:
        overall = "degraded"
    if services.llm == "not_configured":
        overall = "degraded"
    if services.embeddings == "fallback":
        overall = "degraded"
    if services.embeddings == "corrupt":
        overall = "degraded"
    if settings.is_production and services.index in {"missing", "empty"}:
        overall = "unavailable"

    body = HealthResponse(
        status=overall,
        app=settings.app_name,
        version=__version__,
        env=settings.app_env,
        services=services,
    ).model_dump(mode="json")
    return body, 200


def _mount_frontend(app: FastAPI, dist: Path) -> None:
    """Option B — same-origin static UI from Vite build."""
    assets = dist / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets)), name="assets")

    @app.get("/")
    def spa_index() -> FileResponse:
        return FileResponse(dist / "index.html")

    @app.get("/{full_path:path}")
    def spa_fallback(full_path: str) -> FileResponse:
        # API routes registered above take precedence; this catches UI assets / SPA paths.
        candidate = dist / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(dist / "index.html")


def create_app() -> FastAPI:
    """Application factory (tests / production startup)."""
    _configure_logging()
    install_pii_log_filter()
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        # Never abort the process on config issues — /health must stay reachable on Railway.
        try:
            warnings = settings.validate_startup()
            for msg in warnings:
                logger.warning("Startup: %s", msg)
        except ValueError as exc:
            logger.error("Startup configuration invalid (continuing degraded): %s", exc)
        except Exception:
            logger.exception("Unexpected startup validation error (continuing degraded)")
        if settings.is_production:
            logger.info(
                "Production mode — docs=%s serve_frontend=%s index=%s embeddings=%s",
                "off",
                settings.serve_frontend,
                settings.index_status(),
                settings.embedding_status(),
            )
        yield

    docs_enabled = not settings.is_production
    application = FastAPI(
        title=settings.app_name,
        version=__version__,
        description="Facts-only mutual fund FAQ assistant (RAG). No investment advice.",
        lifespan=lifespan,
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
        openapi_url="/openapi.json" if docs_enabled else None,
    )

    cors_regex = (settings.cors_origin_regex or "").strip() or None
    origins = settings.cors_origin_list
    # Never ship with an empty allowlist and no regex — browsers will hard-fail.
    if not origins and not cors_regex:
        origins = ["https://super-waddle-roan.vercel.app"]
        cors_regex = r"https://.*\.vercel\.app"
    try:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_origin_regex=cors_regex,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    except Exception:
        logger.exception("CORS middleware setup failed — falling back to Vercel origin allowlist")
        application.add_middleware(
            CORSMiddleware,
            allow_origins=["https://super-waddle-roan.vercel.app"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    @application.get("/health", response_model=HealthResponse)
    def health() -> JSONResponse:
        """Liveness + dependency status (no secrets exposed)."""
        body, status_code = _health_payload()
        return JSONResponse(content=body, status_code=status_code)

    @application.post("/gate", response_model=GateResponse)
    def gate(req: GateRequest) -> GateResponse:
        """Phase 2 gate: PII → intent → refusal / performance / FACTUAL passthrough."""
        s = get_settings()
        result = gate_message(req.text, thread_id=req.thread_id)
        return GateResponse(
            intent=result.intent.value if result.intent else None,
            blocked=result.blocked,
            ready_for_rag=result.intent is not None
            and result.intent.value == "FACTUAL"
            and not result.blocked,
            response=result.response,
            disclaimer=s.disclaimer,
        )

    @application.post("/ask", response_model=AskResponse)
    def ask_endpoint(req: AskRequest) -> AskResponse:
        """Phase 3: full pipeline → ResponsePayload (gate + RAG when FACTUAL)."""
        s = get_settings()
        payload = ask(req.text, thread_id=req.thread_id)
        return AskResponse(response=payload, disclaimer=s.disclaimer)

    serve_ui = settings.serve_frontend and settings.frontend_ready()
    if serve_ui:
        _mount_frontend(application, settings.frontend_dist_path)
    else:

        @application.get("/")
        def root() -> dict[str, str]:
            s = get_settings()
            payload = {
                "app": s.app_name,
                "version": __version__,
                "disclaimer": s.disclaimer,
                "health": "/health",
                "gate": "/gate",
                "ask": "/ask",
            }
            if not s.is_production:
                payload["docs"] = "/docs"
            return payload

    return application


app = create_app()
