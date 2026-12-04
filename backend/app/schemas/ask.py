"""Request schema for the Ask SpendSense question endpoint."""

from pydantic import BaseModel, Field


class AskQuestionRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=500)
