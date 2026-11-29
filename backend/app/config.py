"""Application settings loaded from environment / .env."""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
logger = logging.getLogger(__name__)

DISCLAIMER_REQUIRED = "Facts-only. No investment advice."


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Mutual Fund FAQ Assistant"
    app_env: str = "development"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: str = (
        "http://127.0.0.1:5173,http://localhost:5173,https://super-waddle-roan.vercel.app"
    )
    # Optional regex for preview hosts (Vercel). Example: https://.*\.vercel\.app
    cors_origin_regex: str = r"https://.*\.vercel\.app"

    # Chat LLM via Groq (OpenAI-compatible /chat/completions). Not used for embeddings.
    llm_api_key: str = ""
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_model: str = "openai/gpt-oss-20b"
    # Production escape hatch: allow extractive offline answers without LLM key.
    allow_offline_llm: bool = True

    embedding_backend: str = "auto"  # auto | openai | tfidf_local | hashing_local | local_minilm
    embedding_api_key: str = ""
    embedding_base_url: str = "https://api.openai.com/v1"
    embedding_model: str = "text-embedding-3-small"
    embedding_batch_size: int = 64
    # Production escape hatch: allow hashing/tfidf index without hard fail.
    allow_fallback_embeddings: bool = True

    corpus_dir: str = "data/corpus"
    index_dir: str = "data/index"
    threads_db_path: str = "backend/.data/threads.db"

    vector_store: str = "chroma"

    child_tokens_target_min: int = 80
    child_tokens_target_max: int = 256
    child_tokens_hard_max: int = 320
    parent_tokens_hard_max: int = 1024
    retrieval_child_top_k: int = 5
    retrieval_rrf_k: int = 60

    disclaimer: str = DISCLAIMER_REQUIRED

    # Option B — serve Vite build from the API process (same origin).
    serve_frontend: bool = False
    frontend_dist: str = "frontend/dist"

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() in {"production", "prod"}

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def corpus_path(self) -> Path:
        return (PROJECT_ROOT / self.corpus_dir).resolve()

    @property
    def index_path(self) -> Path:
        return (PROJECT_ROOT / self.index_dir).resolve()

    @property
    def threads_db(self) -> Path:
        return (PROJECT_ROOT / self.threads_db_path).resolve()

    @property
    def frontend_dist_path(self) -> Path:
        return (PROJECT_ROOT / self.frontend_dist).resolve()

    def active_meta_path(self) -> Path:
        return self.index_path / "active" / "meta.json"

    def load_active_meta(self) -> dict | None:
        path = self.active_meta_path()
        if not path.is_file():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None

    def index_status(self) -> str:
        """Return ready when active index with children exists."""
        path = self.index_path
        if not path.exists():
            return "missing"
        active_children = path / "active" / "children.json"
        if active_children.exists():
            return "ready"
        meaningful = [p for p in path.iterdir() if p.name != ".gitkeep"]
        return "empty" if not meaningful else "empty"

    def llm_status(self) -> str:
        if not self.llm_api_key:
            return "not_configured"
        if "groq.com" in (self.llm_base_url or "").lower():
            return "groq"
        return "configured"

    def embedding_status(self) -> str:
        """
        Index embedding readiness for /health.
        ready | missing | fallback | corrupt
        """
        meta = self.load_active_meta()
        if meta is None:
            return "missing" if self.index_status() != "ready" else "corrupt"
        backend = str(meta.get("embedding_backend") or meta.get("backend") or "")
        if backend in {"hashing_local", "tfidf_local"}:
            return "fallback"
        if backend in {"openai", "local_minilm"}:
            return "ready"
        return "ready" if backend else "corrupt"

    def frontend_ready(self) -> bool:
        dist = self.frontend_dist_path
        return dist.is_dir() and (dist / "index.html").is_file()

    def validate_startup(self) -> list[str]:
        """
        Production hardening checks (deploymentplan §6.3 / §11).
        Returns warning messages. Raises ValueError on hard misconfiguration.
        """
        warnings: list[str] = []

        if self.disclaimer.strip() != DISCLAIMER_REQUIRED:
            raise ValueError(
                f"DISCLAIMER must be exactly {DISCLAIMER_REQUIRED!r} (got {self.disclaimer!r})"
            )

        origins = self.cors_origin_list
        origin_regex = (self.cors_origin_regex or "").strip()
        if self.is_production:
            if not origins and not origin_regex:
                raise ValueError(
                    "Set CORS_ORIGINS (Vercel URL) and/or CORS_ORIGIN_REGEX "
                    "(e.g. https://.*\\.vercel\\.app) in production"
                )
            if any(o == "*" for o in origins):
                raise ValueError("CORS_ORIGINS must not use '*' in production")
            if origin_regex == ".*":
                raise ValueError("CORS_ORIGIN_REGEX must not be a universal match in production")

            if not self.llm_api_key and not self.allow_offline_llm:
                raise ValueError(
                    "LLM_API_KEY required in production "
                    "(set ALLOW_OFFLINE_LLM=true to allow extractive offline)"
                )
            if not self.llm_api_key and self.allow_offline_llm:
                warnings.append("ALLOW_OFFLINE_LLM=true — chat uses extractive offline generator")

            idx = self.index_status()
            if idx in {"missing", "empty"}:
                raise ValueError(
                    f"Active index is {idx}; run `python scripts/ingest.py` before production start"
                )

            emb = self.embedding_status()
            if emb == "fallback":
                # Hashing/tfidf index is common on Railway when OpenAI embeddings
                # are unavailable. Warn instead of killing the process so /health
                # and /ask stay reachable; set EMBEDDING_API_KEY + re-ingest for quality.
                if self.allow_fallback_embeddings:
                    warnings.append(
                        "ALLOW_FALLBACK_EMBEDDINGS=true — dense index is hashing/tfidf fallback"
                    )
                else:
                    warnings.append(
                        "Index uses hashing/tfidf fallback embeddings; "
                        "set EMBEDDING_API_KEY + re-ingest, or ALLOW_FALLBACK_EMBEDDINGS=true"
                    )
            if emb == "corrupt":
                raise ValueError("Active index meta.json missing or unreadable")

            if self.serve_frontend and not self.frontend_ready():
                raise ValueError(
                    f"SERVE_FRONTEND=true but build missing at {self.frontend_dist_path} "
                    "(run scripts/build.ps1 or scripts/build.sh)"
                )
        else:
            if any(o == "*" for o in origins):
                warnings.append("CORS_ORIGINS includes '*' — do not use this in production")
            if self.index_status() != "ready":
                warnings.append("Active index not ready — /ask factual path will be degraded")
            if self.embedding_status() == "fallback":
                warnings.append(
                    "Index uses fallback embeddings — "
                    "re-ingest with EMBEDDING_API_KEY for production"
                )
            if self.serve_frontend and not self.frontend_ready():
                warnings.append(
                    f"SERVE_FRONTEND=true but {self.frontend_dist_path} has no index.html"
                )

        return warnings


@lru_cache
def get_settings() -> Settings:
    return Settings()
