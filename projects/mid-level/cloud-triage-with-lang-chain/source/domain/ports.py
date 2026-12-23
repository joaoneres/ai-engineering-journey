"""Contracts the application depends on. The infrastructure implements them."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any, Generic, Protocol, Self, TypeVar
from uuid import UUID

from domain.document import Chunk, Document, FoundChunk
from domain.events import Prompt, RequestEvent
from domain.inference import Inference
from domain.request import Classification, OperatorAnswer, Request
from domain.values import DocType, EventType, SenderType
from domain.webhook import WebhookDelivery

T = TypeVar("T")


class Clock(Protocol):
    def __call__(self) -> datetime: ...


# --- models -----------------------------------------------------------------


@dataclass
class ModelCallRecord:
    """What a model adapter knows about one call, success or failure."""

    model: str
    input_messages: list[dict[str, Any]] = field(default_factory=list)
    response: dict[str, Any] | None = None
    input_tokens: int = 0
    cached_input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    output_validation_retries: int = 0


@dataclass
class ModelResult(Generic[T]):
    output: T
    record: ModelCallRecord


class LanguageModel(Protocol):
    model_name: str

    async def classify(
        self, prompt: Prompt, sender_type: SenderType, message: str
    ) -> ModelResult[Classification]: ...

    async def answer(self, prompt: Prompt, user_content: str) -> ModelResult[OperatorAnswer]: ...


class EmbeddingModel(Protocol):
    model_name: str

    async def embed_query(self, text: str) -> ModelResult[list[float]]: ...

    async def embed_documents(self, texts: list[str]) -> ModelResult[list[list[float]]]: ...


# --- persistence ------------------------------------------------------------


class RequestRepository(Protocol):
    async def add(self, request: Request) -> None: ...

    async def get(self, request_id: UUID, *, for_update: bool = False) -> Request | None: ...

    async def save(self, request: Request) -> None: ...

    async def list_stale(self, older_than: datetime, limit: int = 100) -> list[Request]: ...


class EventRepository(Protocol):
    async def add(self, event: RequestEvent) -> None: ...

    async def last_of_type(self, request_id: UUID, event_type: EventType) -> RequestEvent | None: ...

    async def list_for_request(self, request_id: UUID) -> list[RequestEvent]: ...


@dataclass(frozen=True)
class UsageLine:
    step: str
    model: str
    calls: int
    failed: int
    input_tokens: int
    cached_input_tokens: int
    output_tokens: int
    estimated_cost: Decimal
    avg_latency_ms: int


class InferenceRepository(Protocol):
    async def add(self, inference: Inference) -> None: ...

    async def add_sources(self, inference_id: UUID, sources: Sequence[FoundChunk]) -> None: ...

    async def usage(self, since: datetime | None = None) -> list[UsageLine]: ...


class DeliveryRepository(Protocol):
    async def add(self, delivery: WebhookDelivery) -> None: ...

    async def get(self, delivery_id: UUID) -> WebhookDelivery | None: ...

    async def save(self, delivery: WebhookDelivery) -> None: ...

    async def list_for_request(self, request_id: UUID) -> list[WebhookDelivery]: ...

    async def claim(self, delivery_id: UUID, now: datetime, lease_seconds: int) -> WebhookDelivery | None:
        """Leases a due pending delivery so only one worker sends it."""
        ...

    async def add_attempt(
        self,
        *,
        delivery_id: UUID,
        attempt_number: int,
        triggered_by: str,
        http_status: int | None,
        error: str | None,
        duration_ms: int,
        attempted_at: datetime,
    ) -> None: ...

    async def list_stale_pending(self, older_than: datetime, limit: int = 100) -> list[WebhookDelivery]: ...


class PromptRepository(Protocol):
    async def latest(self, name: str) -> Prompt | None: ...

    async def get(self, name: str, version: int) -> Prompt | None: ...

    async def add(self, prompt: Prompt) -> None: ...


class DocumentRepository(Protocol):
    async def get(self, doc_type: DocType, version: int) -> Document | None: ...

    async def add(self, document: Document, chunks: Sequence[Chunk]) -> None: ...

    async def search(
        self, embedding: list[float], doc_types: Sequence[DocType], limit: int
    ) -> list[FoundChunk]:
        """Most similar chunks of the latest version of each document."""
        ...

    async def fingerprint(self) -> str:
        """Changes whenever a document version changes. Part of the cache key."""
        ...


class UnitOfWork(Protocol):
    """One database transaction. Commits on success, rolls back on error."""

    requests: RequestRepository
    events: EventRepository
    inferences: InferenceRepository
    deliveries: DeliveryRepository
    prompts: PromptRepository
    documents: DocumentRepository

    async def __aenter__(self) -> Self: ...

    async def __aexit__(self, *exc: object) -> None: ...

    async def try_lock(self, name: str) -> bool:
        """Lock held until the transaction ends. False if someone else holds it."""
        ...


class UnitOfWorkFactory(Protocol):
    def __call__(self) -> UnitOfWork: ...


# --- queue ------------------------------------------------------------------


class MessageKind(StrEnum):
    PROCESS_REQUEST = "process_request"
    DELIVER_WEBHOOK = "deliver_webhook"


@dataclass(frozen=True)
class QueueMessage:
    kind: MessageKind
    entity_id: UUID
    receipt_handle: str
    receive_count: int = 1
    body: str = ""


class Queue(Protocol):
    async def publish(self, kind: MessageKind, entity_id: UUID, delay_seconds: int = 0) -> None: ...

    async def receive(self, max_messages: int, wait_seconds: int) -> list[QueueMessage]: ...

    async def ack(self, message: QueueMessage) -> None: ...

    async def retry_later(self, message: QueueMessage, delay_seconds: int) -> None:
        """Leaves the message in the queue, visible again after the delay."""
        ...

    async def extend(self, message: QueueMessage, seconds: int) -> None: ...

    async def dead_letter(self, message: QueueMessage) -> None:
        """Moves the message to the dead-letter queue."""
        ...

    async def ping(self) -> None: ...


# --- cache ------------------------------------------------------------------


@dataclass(frozen=True)
class CachedAnswer:
    classification: Classification
    answer: OperatorAnswer


class AnswerCache(Protocol):
    async def get(self, key: str) -> CachedAnswer | None: ...

    async def set(self, key: str, value: CachedAnswer) -> None: ...


# --- webhook ----------------------------------------------------------------


@dataclass(frozen=True)
class SendResult:
    http_status: int | None
    error: str | None
    duration_ms: int
    retry_after_seconds: float | None = None


class WebhookSender(Protocol):
    async def send(
        self, url: str, *, delivery_id: UUID, attempt: int, payload: dict[str, Any]
    ) -> SendResult: ...


# --- sanitizer (can run in-process or as a serverless function) -------------


class Sanitizer(Protocol):
    async def sanitize_input(self, sender_type: str, message: str) -> tuple[SenderType, str]:
        """Validates and masks. Raises InvalidInput."""
        ...

    async def postprocess_answer(self, answer: OperatorAnswer, *, has_sources: bool) -> OperatorAnswer: ...
