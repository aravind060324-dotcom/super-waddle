"""Shared response contract (architecture §11)."""

from enum import StrEnum

from pydantic import BaseModel, Field, HttpUrl

DISCLAIMER_DEFAULT = "Facts-only. No investment advice."


class ResponseType(StrEnum):
    ANSWER = "answer"
    REFUSAL = "refusal"
    PERFORMANCE_LINK = "performance_link"
    PRIVACY_REFUSAL = "privacy_refusal"
    ERROR = "error"


class Citation(BaseModel):
    url: HttpUrl | str
    label: str = "Official source"


class ResponsePayload(BaseModel):
    """Canonical assistant message payload used by API and UI."""

    thread_id: str
    type: ResponseType
    text: str = Field(..., description="At most 3 sentences for answer/refusal body")
    citation: Citation | None = None
    last_updated: str | None = Field(
        default=None,
        description="YYYY-MM-DD or 'unknown'",
    )
    disclaimer: str = DISCLAIMER_DEFAULT


class HealthServices(BaseModel):
    api: str = "ok"
    llm: str = "not_configured"
    index: str = "empty"
    embeddings: str = "missing"


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str
    env: str
    services: HealthServices
