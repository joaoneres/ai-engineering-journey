from dataclasses import dataclass
import datetime as dt
from datetime import datetime
from uuid import UUID, uuid4

from domain.errors import InvalidInput, InvalidTransition
from domain.values import (
    MAX_MESSAGE_LENGTH,
    RequestStatus,
    RequestType,
    SenderType,
    Urgency,
)

# Temporary model errors are retried until the request has been picked up this many times.
MAX_PROCESSING_ATTEMPTS = 3
# Wait before the next processing attempt, indexed by the attempt that failed (1, 2).
PROCESSING_RETRY_DELAYS_SECONDS = (15, 60)
# A request that stays in `processing` longer than this is handled by the sweep routine.
STALE_PROCESSING_SECONDS = 10 * 60


@dataclass(frozen=True)
class Classification:
    request_type: RequestType
    order_id: str | None = None
    city: str | None = None
    date: dt.date | None = None
    urgency: Urgency | None = None


@dataclass(frozen=True)
class OperatorAnswer:
    summary: str
    suggested_action: str
    needs_human: bool


def validate_input(sender_type: str, message: str) -> tuple[SenderType, str]:
    errors: list[str] = []
    try:
        sender = SenderType(sender_type)
    except ValueError:
        sender = None
        errors.append("sender_type must be customer, operator or partner")
    text = (message or "").strip()
    if not text:
        errors.append("message must not be empty")
    elif len(text) > MAX_MESSAGE_LENGTH:
        errors.append(f"message must have at most {MAX_MESSAGE_LENGTH} characters")
    if errors:
        raise InvalidInput(errors)
    assert sender is not None
    return sender, text


@dataclass
class Request:
    id: UUID
    sender_type: SenderType
    message: str  # already masked; the original is never stored
    status: RequestStatus
    created_at: datetime
    updated_at: datetime
    classification: Classification | None = None
    answer: OperatorAnswer | None = None
    error_code: str | None = None
    answered_from_cache: bool = False
    processing_attempts: int = 0

    @classmethod
    def receive(cls, sender_type: SenderType, masked_message: str, now: datetime) -> "Request":
        return cls(
            id=uuid4(),
            sender_type=sender_type,
            message=masked_message,
            status=RequestStatus.RECEIVED,
            created_at=now,
            updated_at=now,
        )

    @property
    def is_final(self) -> bool:
        return self.status in (RequestStatus.DONE, RequestStatus.ERROR)

    @property
    def can_retry_processing(self) -> bool:
        return self.processing_attempts < MAX_PROCESSING_ATTEMPTS

    def next_processing_delay(self) -> int:
        index = min(self.processing_attempts, len(PROCESSING_RETRY_DELAYS_SECONDS)) - 1
        return PROCESSING_RETRY_DELAYS_SECONDS[max(index, 0)]

    def start_processing(self, now: datetime) -> None:
        if self.is_final:
            raise InvalidTransition(f"request {self.id} is already {self.status}")
        self.status = RequestStatus.PROCESSING
        self.processing_attempts += 1
        self.updated_at = now

    def complete(
        self,
        classification: Classification,
        answer: OperatorAnswer,
        now: datetime,
        *,
        from_cache: bool = False,
    ) -> None:
        if self.status != RequestStatus.PROCESSING:
            raise InvalidTransition(f"request {self.id} is {self.status}, not processing")
        self.classification = classification
        self.answer = answer
        self.answered_from_cache = from_cache
        self.error_code = None
        self.status = RequestStatus.DONE
        self.updated_at = now

    def fail(self, error_code: str, now: datetime) -> None:
        if self.is_final:
            raise InvalidTransition(f"request {self.id} is already {self.status}")
        self.error_code = error_code
        self.status = RequestStatus.ERROR
        self.updated_at = now

    def is_stale(self, now: datetime) -> bool:
        return (
            self.status in (RequestStatus.RECEIVED, RequestStatus.PROCESSING)
            and (now - self.updated_at).total_seconds() > STALE_PROCESSING_SECONDS
        )
