"""API models for Phase 2 gate endpoint."""

from pydantic import BaseModel, Field

from app.schemas.response import ResponsePayload


class GateRequest(BaseModel):
    text: str = Field(..., min_length=0, max_length=4000)
    thread_id: str = "gate"


class GateResponse(BaseModel):
    intent: str | None
    blocked: bool
    ready_for_rag: bool
    response: ResponsePayload | None = None
    disclaimer: str = "Facts-only. No investment advice."
