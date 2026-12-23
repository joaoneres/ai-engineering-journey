import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID, uuid4

from domain.errors import InvalidTransition
from domain.values import AttemptTrigger, DeliveryStatus, RetryFilter

# Confirmed retry policy (15/12/2026).
MAX_ATTEMPTS = 5
REQUEST_TIMEOUT_SECONDS = 10
# Wait after attempt 1, 2, 3 and 4.
BASE_DELAYS_SECONDS = (30, 120, 300, 900)
JITTER_RATIO = 0.2
# SQS accepts at most 15 minutes of delay.
MAX_DELAY_SECONDS = 900
RETRYABLE_STATUS = frozenset({408, 429})
MANUAL_RETRY_COOLDOWN_SECONDS = 60
# A pending delivery whose next attempt is this late is re-queued by the sweep routine.
STALE_PENDING_SECONDS = 120
# While one worker sends, the delivery is leased so another worker skips it.
LEASE_SECONDS = 60


class Outcome(StrEnum):
    SUCCESS = "success"
    RETRY = "retry"
    FAIL = "fail"


def classify_outcome(http_status: int | None) -> Outcome:
    """`http_status` is None for a timeout or a connection failure."""
    if http_status is None:
        return Outcome.RETRY
    if 200 <= http_status < 300:
        return Outcome.SUCCESS
    if http_status >= 500 or http_status in RETRYABLE_STATUS:
        return Outcome.RETRY
    return Outcome.FAIL


def retry_delay_seconds(
    attempts_made: int, *, retry_after: float | None = None, jitter: float = 0.0
) -> int:
    """Wait before the next attempt.

    `attempts_made` is how many attempts already happened (1 to 4).
    `jitter` is a number between -1 and 1; the wait varies by up to 20%.
    `Retry-After` wins when it is longer. The result never passes 15 minutes.
    """
    index = min(max(attempts_made, 1), len(BASE_DELAYS_SECONDS)) - 1
    delay = BASE_DELAYS_SECONDS[index] * (1 + JITTER_RATIO * max(-1.0, min(1.0, jitter)))
    if retry_after is not None and retry_after > delay:
        delay = retry_after
    return max(1, min(MAX_DELAY_SECONDS, math.ceil(delay)))


@dataclass
class WebhookDelivery:
    request_id: UUID
    target_url: str
    status: DeliveryStatus
    next_attempt_at: datetime
    created_at: datetime
    attempt_count: int = 0
    manual_retry_count: int = 0
    max_attempts: int = MAX_ATTEMPTS
    last_attempt_at: datetime | None = None
    last_http_status: int | None = None
    last_error: str | None = None
    delivered_at: datetime | None = None
    id: UUID = field(default_factory=uuid4)

    @classmethod
    def create(cls, request_id: UUID, target_url: str, now: datetime) -> "WebhookDelivery":
        return cls(
            request_id=request_id,
            target_url=target_url,
            status=DeliveryStatus.PENDING,
            next_attempt_at=now,
            created_at=now,
        )

    @property
    def next_trigger(self) -> AttemptTrigger:
        if self.manual_retry_count > 0 and self.attempt_count == 0:
            return AttemptTrigger.MANUAL
        return AttemptTrigger.AUTO

    def is_due(self, now: datetime, tolerance_seconds: int = 5) -> bool:
        return (
            self.status == DeliveryStatus.PENDING
            and self.next_attempt_at <= now + timedelta(seconds=tolerance_seconds)
        )

    def begin_attempt(self, now: datetime) -> tuple[int, AttemptTrigger]:
        if self.status != DeliveryStatus.PENDING:
            raise InvalidTransition(f"delivery {self.id} is {self.status}")
        trigger = self.next_trigger
        self.attempt_count += 1
        self.last_attempt_at = now
        return self.attempt_count, trigger

    def succeed(self, http_status: int, now: datetime) -> None:
        self.status = DeliveryStatus.SUCCEEDED
        self.last_http_status = http_status
        self.last_error = None
        self.delivered_at = now

    def fail_permanently(self, http_status: int | None, error: str) -> None:
        self.status = DeliveryStatus.FAILED
        self.last_http_status = http_status
        self.last_error = error

    def fail_temporarily(
        self, http_status: int | None, error: str, now: datetime, delay_seconds: int
    ) -> bool:
        """Returns True when there is another attempt, False when exhausted."""
        self.last_http_status = http_status
        self.last_error = error
        if self.attempt_count >= self.max_attempts:
            self.status = DeliveryStatus.EXHAUSTED
            return False
        self.next_attempt_at = now + timedelta(seconds=delay_seconds)
        return True

    def selected_by(self, only: RetryFilter) -> bool:
        if only == RetryFilter.FAILED:
            return self.status in (DeliveryStatus.FAILED, DeliveryStatus.EXHAUSTED)
        return self.status == DeliveryStatus.PENDING

    def reset_for_manual_retry(self, now: datetime) -> None:
        if self.status == DeliveryStatus.SUCCEEDED:
            raise InvalidTransition("a delivery that succeeded is never resent")
        self.status = DeliveryStatus.PENDING
        self.attempt_count = 0
        self.next_attempt_at = now
        self.manual_retry_count += 1
