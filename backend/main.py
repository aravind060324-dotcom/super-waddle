"""Uvicorn entry when Railway root directory is `backend/` (`uvicorn main:app`)."""

from app.main import app

__all__ = ["app"]
