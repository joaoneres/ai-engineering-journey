from typing import Literal

from pydantic import BaseModel, Field

from domain.values import MAX_MESSAGE_LENGTH


class SubmitBody(BaseModel):
    sender_type: Literal["customer", "operator", "partner"]
    message: str = Field(min_length=1, max_length=MAX_MESSAGE_LENGTH)


class Accepted(BaseModel):
    id: str
    status: str


class Extracted(BaseModel):
    order_id: str | None
    city: str | None
    date: str | None
    urgency: Literal["low", "medium", "high"] | None


class Answer(BaseModel):
    summary: str
    suggested_action: str
    needs_human: bool


class RequestOut(BaseModel):
    id: str
    status: Literal["received", "processing", "done", "error"]
    request_type: Literal["pickup", "delivery", "incident", "other"] | None
    extracted: Extracted
    answer: Answer | None
    error: str | None
    created_at: str


class RetriedItem(BaseModel):
    delivery_id: str
    previous_status: str


class SkippedItem(BaseModel):
    delivery_id: str
    reason: str


class RetryOut(BaseModel):
    request_id: str
    retried: list[RetriedItem]
    skipped: list[SkippedItem]


class Health(BaseModel):
    status: Literal["ok"]
