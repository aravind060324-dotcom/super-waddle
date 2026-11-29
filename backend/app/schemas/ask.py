"""API models for Phase 3 ask endpoint."""

from pydantic import BaseModel, Field

from app.schemas.response import ResponsePayload


class AskRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=4000)
    thread_id: str = "ask"


class AskResponse(BaseModel):
    response: ResponsePayload
    disclaimer: str = "Facts-only. No investment advice."
