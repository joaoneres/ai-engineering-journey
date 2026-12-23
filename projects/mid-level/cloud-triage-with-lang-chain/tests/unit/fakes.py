"""In-memory doubles of the domain ports, for unit tests."""

import copy
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from domain.document import Chunk, Document, FoundChunk
from domain.errors import ModelCallError
from domain.events import Prompt, RequestEvent
from domain.inference import Inference
from domain.ports import (
    CachedAnswer,
    MessageKind,
    ModelCallRecord,
    ModelResult,
    QueueMessage,
    SendResult,
)
from domain.request import Classification, OperatorAnswer, Request
from domain.values import DeliveryStatus, DocType, EventType, RequestStatus, RequestType, SenderType
from domain.webhook import WebhookDelivery


class Clock:
    def __init__(self, start: datetime | None = None) -> None:
        self.now = start or datetime(2026, 12, 14, 15, 0, tzinfo=UTC)  # a Monday, off-peak

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


@dataclass
class Store:
    requests: dict[UUID, Request] = field(default_factory=dict)
    events: list[RequestEvent] = field(default_factory=list)
    inferences: list[Inference] = field(default_factory=list)
    sources: list[tuple[UUID, UUID, float]] = field(default_factory=list)
    deliveries: dict[UUID, WebhookDelivery] = field(default_factory=dict)
    attempts: list[dict[str, Any]] = field(default_factory=list)
    prompts: list[Prompt] = field(default_factory=list)
    documents: dict[UUID, Document] = field(default_factory=dict)
    chunks: list[Chunk] = field(default_factory=list)
    search_result: list[FoundChunk] = field(default_factory=list)


class _Requests:
    def __init__(self, s: Store) -> None:
        self.s = s

    async def add(self, r: Request) -> None:
        self.s.requests[r.id] = copy.deepcopy(r)

    async def get(self, request_id: UUID, *, for_update: bool = False) -> Request | None:
        r = self.s.requests.get(request_id)
        return copy.deepcopy(r) if r else None

    async def save(self, r: Request) -> None:
        self.s.requests[r.id] = copy.deepcopy(r)

    async def list_stale(self, older_than: datetime, limit: int = 100) -> list[Request]:
        return [
            copy.deepcopy(r)
            for r in self.s.requests.values()
            if r.status in (RequestStatus.RECEIVED, RequestStatus.PROCESSING) and r.updated_at < older_than
        ]


class _Events:
    def __init__(self, s: Store) -> None:
        self.s = s

    async def add(self, e: RequestEvent) -> None:
        self.s.events.append(e)

    async def last_of_type(self, request_id: UUID, event_type: EventType) -> RequestEvent | None:
        found = [e for e in self.s.events if e.request_id == request_id and e.event_type == event_type]
        return found[-1] if found else None

    async def list_for_request(self, request_id: UUID) -> list[RequestEvent]:
        return [e for e in self.s.events if e.request_id == request_id]


class _Inferences:
    def __init__(self, s: Store) -> None:
        self.s = s

    async def add(self, i: Inference) -> None:
        self.s.inferences.append(i)

    async def add_sources(self, inference_id: UUID, sources: Sequence[FoundChunk]) -> None:
        self.s.sources.extend((inference_id, c.chunk_id, c.similarity) for c in sources)

    async def usage(self, since: datetime | None = None) -> list:  # type: ignore[type-arg]
        return []


class _Deliveries:
    def __init__(self, s: Store) -> None:
        self.s = s

    async def add(self, d: WebhookDelivery) -> None:
        self.s.deliveries[d.id] = copy.deepcopy(d)

    async def get(self, delivery_id: UUID) -> WebhookDelivery | None:
        d = self.s.deliveries.get(delivery_id)
        return copy.deepcopy(d) if d else None

    async def save(self, d: WebhookDelivery) -> None:
        self.s.deliveries[d.id] = copy.deepcopy(d)

    async def list_for_request(self, request_id: UUID) -> list[WebhookDelivery]:
        return [copy.deepcopy(d) for d in self.s.deliveries.values() if d.request_id == request_id]

    async def claim(self, delivery_id: UUID, now: datetime, lease_seconds: int) -> WebhookDelivery | None:
        d = self.s.deliveries.get(delivery_id)
        if d is None or not d.is_due(now):
            return None
        d.next_attempt_at = now + timedelta(seconds=lease_seconds)
        return copy.deepcopy(d)

    async def add_attempt(self, **kwargs: Any) -> None:
        self.s.attempts.append(kwargs)

    async def list_stale_pending(self, older_than: datetime, limit: int = 100) -> list[WebhookDelivery]:
        return [
            copy.deepcopy(d)
            for d in self.s.deliveries.values()
            if d.status == DeliveryStatus.PENDING and d.next_attempt_at < older_than
        ]


class _Prompts:
    def __init__(self, s: Store) -> None:
        self.s = s

    async def latest(self, name: str) -> Prompt | None:
        found = sorted((p for p in self.s.prompts if p.name == name), key=lambda p: p.version)
        return found[-1] if found else None

    async def get(self, name: str, version: int) -> Prompt | None:
        return next((p for p in self.s.prompts if p.name == name and p.version == version), None)

    async def add(self, p: Prompt) -> None:
        self.s.prompts.append(p)


class _Documents:
    def __init__(self, s: Store) -> None:
        self.s = s

    async def get(self, doc_type: DocType, version: int) -> Document | None:
        return next((d for d in self.s.documents.values() if d.doc_type == doc_type and d.version == version), None)

    async def add(self, d: Document, chunks: Sequence[Chunk]) -> None:
        self.s.documents[d.id] = d
        self.s.chunks.extend(chunks)

    async def search(self, embedding: list[float], doc_types: Sequence[DocType], limit: int) -> list[FoundChunk]:
        return [c for c in self.s.search_result if not doc_types or c.doc_type in doc_types][:limit]

    async def fingerprint(self) -> str:
        return ";".join(sorted(f"{d.doc_type}:{d.version}" for d in self.s.documents.values()))


class FakeUow:
    def __init__(self, s: Store) -> None:
        self.requests = _Requests(s)
        self.events = _Events(s)
        self.inferences = _Inferences(s)
        self.deliveries = _Deliveries(s)
        self.prompts = _Prompts(s)
        self.documents = _Documents(s)
        self.locked = False

    async def __aenter__(self) -> "FakeUow":
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    async def try_lock(self, name: str) -> bool:
        return not self.locked


class FakeQueue:
    def __init__(self) -> None:
        self.published: list[tuple[MessageKind, UUID, int]] = []
        self.fail = False
        self.acked: list[QueueMessage] = []
        self.dead: list[QueueMessage] = []
        self.delayed: list[tuple[QueueMessage, int]] = []

    async def publish(self, kind: MessageKind, entity_id: UUID, delay_seconds: int = 0) -> None:
        if self.fail:
            raise ConnectionError("queue down")
        self.published.append((kind, entity_id, delay_seconds))

    async def receive(self, max_messages: int, wait_seconds: int) -> list[QueueMessage]:
        return []

    async def ack(self, message: QueueMessage) -> None:
        self.acked.append(message)

    async def retry_later(self, message: QueueMessage, delay_seconds: int) -> None:
        self.delayed.append((message, delay_seconds))

    async def extend(self, message: QueueMessage, seconds: int) -> None:
        return None

    async def dead_letter(self, message: QueueMessage) -> None:
        self.dead.append(message)

    async def ping(self) -> None:
        return None


class FakeCache:
    def __init__(self) -> None:
        self.data: dict[str, CachedAnswer] = {}
        self.broken = False

    async def get(self, key: str) -> CachedAnswer | None:
        if self.broken:
            raise ConnectionError("redis down")
        return self.data.get(key)

    async def set(self, key: str, value: CachedAnswer) -> None:
        if self.broken:
            raise ConnectionError("redis down")
        self.data[key] = value


class FakeLlm:
    model_name = "deepseek-flash"

    def __init__(self) -> None:
        self.classification = Classification(RequestType.PICKUP, order_id="1234", city="Campinas")
        self.answer_value = OperatorAnswer("Coleta não feita", "Reagendar a coleta", False)
        self.errors: list[ModelCallError] = []
        self.calls: list[str] = []

    def _record(self) -> ModelCallRecord:
        return ModelCallRecord(model=self.model_name, input_tokens=100, cached_input_tokens=20, output_tokens=30, latency_ms=5)

    async def classify(self, prompt: Prompt, sender_type: SenderType, message: str) -> ModelResult[Classification]:
        self.calls.append("classify")
        if self.errors:
            raise self.errors.pop(0)
        return ModelResult(self.classification, self._record())

    async def answer(self, prompt: Prompt, user_content: str) -> ModelResult[OperatorAnswer]:
        self.calls.append("answer")
        self.last_answer_input = user_content
        return ModelResult(self.answer_value, self._record())


class FakeEmbedder:
    model_name = "text-embedding-3-small"

    def __init__(self) -> None:
        self.batches: list[int] = []

    async def embed_query(self, text: str) -> ModelResult[list[float]]:
        return ModelResult([0.1] * 4, ModelCallRecord(model=self.model_name, input_tokens=10))

    async def embed_documents(self, texts: list[str]) -> ModelResult[list[list[float]]]:
        self.batches.append(len(texts))
        return ModelResult([[0.1] * 4 for _ in texts], ModelCallRecord(model=self.model_name, input_tokens=len(texts)))


class FakeSender:
    def __init__(self) -> None:
        self.results: list[SendResult] = []
        self.sent: list[dict[str, Any]] = []

    async def send(self, url: str, *, delivery_id: UUID, attempt: int, payload: dict[str, Any]) -> SendResult:
        self.sent.append({"url": url, "delivery_id": delivery_id, "attempt": attempt, "payload": payload})
        return self.results.pop(0) if self.results else SendResult(200, None, 3)
