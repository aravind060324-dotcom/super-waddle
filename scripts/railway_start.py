#!/usr/bin/env python3
"""Railway/Render entrypoint — no bash (avoids CRLF / missing-bash failures)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
INDEX_CHILDREN = ROOT / "data" / "index" / "active" / "children.json"


def _env_defaults() -> None:
    os.environ.setdefault("APP_ENV", "production")
    os.environ.setdefault("SERVE_FRONTEND", "false")
    os.environ.setdefault("ALLOW_FALLBACK_EMBEDDINGS", "true")
    os.environ.setdefault("ALLOW_OFFLINE_LLM", "true")
    os.environ.setdefault("DISCLAIMER", "Facts-only. No investment advice.")
    os.environ.setdefault("CORS_ORIGIN_REGEX", r"https://.*\.vercel\.app")
    os.environ["PYTHONPATH"] = str(BACKEND)
    # Force hashing unless an explicit OpenAI re-ingest is requested. A configured
    # EMBEDDING_API_KEY otherwise makes auto/openai ingest fail and crash the boot.
    if os.environ.get("RAILWAY_REINGEST", "false").lower() != "true":
        os.environ["EMBEDDING_BACKEND"] = "hashing_local"


def _run_ingest() -> bool:
    print(f"Running ingest (EMBEDDING_BACKEND={os.environ.get('EMBEDDING_BACKEND', 'auto')})...")
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "ingest.py")],
        cwd=str(ROOT),
        env=os.environ.copy(),
    )
    if proc.returncode == 0:
        print("Ingest OK")
        return True
    print("WARN: ingest failed (check EMBEDDING_API_KEY / OpenAI credits)", file=sys.stderr)
    return False


def main() -> int:
    _env_defaults()
    os.chdir(ROOT)

    reingest = os.environ.get("RAILWAY_REINGEST", "false").lower() == "true"
    if reingest:
        _run_ingest()
    elif not INDEX_CHILDREN.is_file():
        _run_ingest()
    else:
        print(f"Using existing active index at {INDEX_CHILDREN.parent}/")

    if not INDEX_CHILDREN.is_file():
        print("ERROR: data/index/active/children.json missing — cannot serve /ask", file=sys.stderr)
        return 1

    port = int(os.environ.get("PORT", "8000"))
    print(f"Starting uvicorn on 0.0.0.0:{port} (APP_ENV={os.environ.get('APP_ENV')})")
    os.chdir(ROOT)
    if str(BACKEND) not in sys.path:
        sys.path.insert(0, str(BACKEND))

    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=port,
        proxy_headers=True,
        forwarded_allow_ips="*",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
