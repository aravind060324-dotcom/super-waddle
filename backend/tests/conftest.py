"""Test bootstrap — keep suite off production hard-fail paths from a local .env."""

from __future__ import annotations

import os

# Environment variables win over .env file in pydantic-settings.
os.environ["APP_ENV"] = "development"
os.environ["SERVE_FRONTEND"] = "false"
# Allow extractive path in any test that briefly flips APP_ENV.
os.environ.setdefault("ALLOW_OFFLINE_LLM", "true")
os.environ.setdefault("ALLOW_FALLBACK_EMBEDDINGS", "true")
