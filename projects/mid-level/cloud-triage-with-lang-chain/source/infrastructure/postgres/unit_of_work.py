import hashlib
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from typing import Any, Self
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool, PoolTimeout

from domain.document import Chunk, Document, FoundChunk
from domain.errors import ServiceUnavailable
from domain.events import Prompt, RequestEvent
from domain.inference import Inference
from domain.ports import UsageLine
from domain.request import Classification, OperatorAnswer, Request
from domain.values import (
    Actor,
    DeliveryStatus,
    DocType,
    EventType,
    RequestStatus,
    RequestType,
    SenderType,
    Urgency,
)
from domain.webhook import WebhookDelivery

Row = dict[str, Any]


def _request_from_row(row: Row) -> Request:
    classification = None
    if row["request_type"]:
        classification = Classification(
            request_type=RequestType(row["request_type"]),
            order_id=row["order_id"],
            city=row["city"],
            date=row["date"],
            urgency=Urgency(row["urgency"]) if row["urgency"] else None,
        )
    answer = None
    if row["answer_summary"] is not None:
        answer = OperatorAnswer(row["answer_summary"], row["suggested_action"], bool(row["needs_human"]))
    return Request(
        id=row["id"],
        sender_type=SenderType(row["sender_type"]),
        message=row["message"],
        status=RequestStatus(row["status"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        classification=classification,
        answer=answer,
        error_code=row["error_code"],
        answered_from_cache=row["answered_from_cache"],
        processing_attempts=row["processing_attempts"],
    )


def _delivery_from_row(row: Row) -> WebhookDelivery:
    return WebhookDelivery(
        id=row["id"],
        request_id=row["request_id"],
        target_url=row["target_url"],
        status=DeliveryStatus(row["status"]),
        attempt_count=row["attempt_count"],
        manual_retry_count=row["manual_retry_count"],
        max_attempts=row["max_attempts"],
        next_attempt_at=row["next_attempt_at"],
        last_attempt_at=row["last_attempt_at"],
        last_http_status=row["last_http_status"],
        last_error=row["last_error"],
        delivered_at=row["delivered_at"],
        created_at=row["created_at"],
    )


class _Repo:
    def __init__(self, connection: psycopg.AsyncConnection) -> None:
        self._c = connection

    async def _one(self, sql: str, params: Sequence[Any] = ()) -> Row | None:
        cursor = await self._c.execute(sql, params)  # type: ignore[arg-type]
        return await cursor.fetchone()  # type: ignore[return-value]

    async def _all(self, sql: str, params: Sequence[Any] = ()) -> list[Row]:
        cursor = await self._c.execute(sql, params)  # type: ignore[arg-type]
        return await cursor.fetchall()  # type: ignore[return-value]


class PgRequests(_Repo):
    _COLUMNS = (
        "id, sender_type, message, request_type, order_id, city, date, urgency, answer_summary, "
        "suggested_action, needs_human, error_code, status, answered_from_cache, processing_attempts, "
        "created_at, updated_at"
    )

    @staticmethod
    def _values(request: Request) -> tuple[Any, ...]:
        c = request.classification
        a = request.answer
        return (
            request.id,
            request.sender_type.value,
            request.message,
            c.request_type.value if c else None,
            c.order_id if c else None,
            c.city if c else None,
            c.date if c else None,
            c.urgency.value if c and c.urgency else None,
            a.summary if a else None,
            a.suggested_action if a else None,
            a.needs_human if a else None,
            request.error_code,
            request.status.value,
            request.answered_from_cache,
            request.processing_attempts,
            request.created_at,
            request.updated_at,
        )

    async def add(self, request: Request) -> None:
        await self._c.execute(
            f"INSERT INTO requests ({self._COLUMNS}) VALUES ({', '.join(['%s'] * 17)})",
            self._values(request),
        )

    async def get(self, request_id: UUID, *, for_update: bool = False) -> Request | None:
        lock = " FOR UPDATE" if for_update else ""
        row = await self._one(f"SELECT {self._COLUMNS} FROM requests WHERE id = %s{lock}", (request_id,))
        return _request_from_row(row) if row else None

    async def save(self, request: Request) -> None:
        names = [name.strip() for name in self._COLUMNS.split(",")][1:]
        assignments = ", ".join(f"{name} = %s" for name in names)
        values = self._values(request)
        await self._c.execute(f"UPDATE requests SET {assignments} WHERE id = %s", (*values[1:], values[0]))

    async def list_stale(self, older_than: datetime, limit: int = 100) -> list[Request]:
        rows = await self._all(
            f"SELECT {self._COLUMNS} FROM requests WHERE status IN ('received', 'processing') "
            "AND updated_at < %s ORDER BY updated_at LIMIT %s",
            (older_than, limit),
        )
        return [_request_from_row(row) for row in rows]


class PgEvents(_Repo):
    async def add(self, event: RequestEvent) -> None:
        await self._c.execute(
            "INSERT INTO request_events (id, request_id, event_type, actor, details, created_at) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (event.id, event.request_id, event.event_type.value, event.actor.value, Jsonb(event.details), event.created_at),
        )

    @staticmethod
    def _from_row(row: Row) -> RequestEvent:
        return RequestEvent(
            id=row["id"],
            request_id=row["request_id"],
            event_type=EventType(row["event_type"]),
            actor=Actor(row["actor"]),
            details=row["details"],
            created_at=row["created_at"],
        )

    async def last_of_type(self, request_id: UUID, event_type: EventType) -> RequestEvent | None:
        row = await self._one(
            "SELECT * FROM request_events WHERE request_id = %s AND event_type = %s "
            "ORDER BY created_at DESC LIMIT 1",
            (request_id, event_type.value),
        )
        return self._from_row(row) if row else None

    async def list_for_request(self, request_id: UUID) -> list[RequestEvent]:
        rows = await self._all(
            "SELECT * FROM request_events WHERE request_id = %s ORDER BY created_at, event_type", (request_id,)
        )
        return [self._from_row(row) for row in rows]


class PgInferences(_Repo):
    async def add(self, inference: Inference) -> None:
        await self._c.execute(
            "INSERT INTO inferences (id, request_id, prompt_id, step, attempt, model, input_messages, response, "
            "output_validation_retries, input_tokens, cached_input_tokens, output_tokens, latency_ms, "
            "estimated_cost, status, error, created_at) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                inference.id,
                inference.request_id,
                inference.prompt_id,
                inference.step.value,
                inference.attempt,
                inference.model,
                Jsonb(inference.input_messages),
                Jsonb(inference.response) if inference.response is not None else None,
                inference.output_validation_retries,
                inference.input_tokens,
                inference.cached_input_tokens,
                inference.output_tokens,
                inference.latency_ms,
                inference.estimated_cost,
                inference.status.value,
                inference.error,
                inference.created_at,
            ),
        )

    async def add_sources(self, inference_id: UUID, sources: Sequence[FoundChunk]) -> None:
        async with self._c.cursor() as cursor:
            await cursor.executemany(
                "INSERT INTO inference_sources (inference_id, chunk_id, similarity) VALUES (%s, %s, %s)",
                [(inference_id, chunk.chunk_id, chunk.similarity) for chunk in sources],
            )

    async def usage(self, since: datetime | None = None) -> list[UsageLine]:
        rows = await self._all(
            "SELECT step, model, count(*) AS calls, count(*) FILTER (WHERE status = 'failed') AS failed, "
            "coalesce(sum(input_tokens), 0) AS input_tokens, "
            "coalesce(sum(cached_input_tokens), 0) AS cached_input_tokens, "
            "coalesce(sum(output_tokens), 0) AS output_tokens, "
            "coalesce(sum(estimated_cost), 0) AS estimated_cost, "
            "coalesce(avg(latency_ms), 0)::int AS avg_latency_ms "
            "FROM inferences WHERE (%s::timestamptz IS NULL OR created_at >= %s) "
            "GROUP BY step, model ORDER BY step, model",
            (since, since),
        )
        return [
            UsageLine(
                step=row["step"],
                model=row["model"],
                calls=row["calls"],
                failed=row["failed"],
                input_tokens=row["input_tokens"],
                cached_input_tokens=row["cached_input_tokens"],
                output_tokens=row["output_tokens"],
                estimated_cost=Decimal(row["estimated_cost"]),
                avg_latency_ms=row["avg_latency_ms"],
            )
            for row in rows
        ]


class PgDeliveries(_Repo):
    _COLUMNS = (
        "id, request_id, target_url, status, attempt_count, manual_retry_count, max_attempts, next_attempt_at, "
        "last_attempt_at, last_http_status, last_error, delivered_at, created_at"
    )

    @staticmethod
    def _values(d: WebhookDelivery) -> tuple[Any, ...]:
        return (
            d.id,
            d.request_id,
            d.target_url,
            d.status.value,
            d.attempt_count,
            d.manual_retry_count,
            d.max_attempts,
            d.next_attempt_at,
            d.last_attempt_at,
            d.last_http_status,
            d.last_error,
            d.delivered_at,
            d.created_at,
        )

    async def add(self, delivery: WebhookDelivery) -> None:
        await self._c.execute(
            f"INSERT INTO webhook_deliveries ({self._COLUMNS}) VALUES ({', '.join(['%s'] * 13)})",
            self._values(delivery),
        )

    async def get(self, delivery_id: UUID) -> WebhookDelivery | None:
        row = await self._one(f"SELECT {self._COLUMNS} FROM webhook_deliveries WHERE id = %s", (delivery_id,))
        return _delivery_from_row(row) if row else None

    async def save(self, delivery: WebhookDelivery) -> None:
        names = [name.strip() for name in self._COLUMNS.split(",")][1:]
        assignments = ", ".join(f"{name} = %s" for name in names)
        values = self._values(delivery)
        await self._c.execute(
            f"UPDATE webhook_deliveries SET {assignments} WHERE id = %s", (*values[1:], values[0])
        )

    async def list_for_request(self, request_id: UUID) -> list[WebhookDelivery]:
        rows = await self._all(
            f"SELECT {self._COLUMNS} FROM webhook_deliveries WHERE request_id = %s ORDER BY created_at FOR UPDATE",
            (request_id,),
        )
        return [_delivery_from_row(row) for row in rows]

    async def claim(self, delivery_id: UUID, now: datetime, lease_seconds: int) -> WebhookDelivery | None:
        row = await self._one(
            f"UPDATE webhook_deliveries SET next_attempt_at = %s + make_interval(secs => %s) "
            "WHERE id = %s AND status = 'pending' AND next_attempt_at <= %s + interval '5 seconds' "
            f"RETURNING {self._COLUMNS}",
            (now, lease_seconds, delivery_id, now),
        )
        return _delivery_from_row(row) if row else None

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
    ) -> None:
        await self._c.execute(
            "INSERT INTO webhook_attempts (id, delivery_id, attempt_number, triggered_by, http_status, error, "
            "duration_ms, attempted_at) VALUES (gen_random_uuid(), %s, %s, %s, %s, %s, %s, %s)",
            (delivery_id, attempt_number, triggered_by, http_status, error, duration_ms, attempted_at),
        )

    async def list_stale_pending(self, older_than: datetime, limit: int = 100) -> list[WebhookDelivery]:
        rows = await self._all(
            f"SELECT {self._COLUMNS} FROM webhook_deliveries WHERE status = 'pending' AND next_attempt_at < %s "
            "ORDER BY next_attempt_at LIMIT %s FOR UPDATE SKIP LOCKED",
            (older_than, limit),
        )
        return [_delivery_from_row(row) for row in rows]


class PgPrompts(_Repo):
    async def latest(self, name: str) -> Prompt | None:
        row = await self._one(
            "SELECT id, name, version, content FROM prompts WHERE name = %s ORDER BY version DESC LIMIT 1", (name,)
        )
        return Prompt(row["name"], row["version"], row["content"], row["id"]) if row else None

    async def get(self, name: str, version: int) -> Prompt | None:
        row = await self._one(
            "SELECT id, name, version, content FROM prompts WHERE name = %s AND version = %s", (name, version)
        )
        return Prompt(row["name"], row["version"], row["content"], row["id"]) if row else None

    async def add(self, prompt: Prompt) -> None:
        await self._c.execute(
            "INSERT INTO prompts (id, name, version, content) VALUES (%s, %s, %s, %s)",
            (prompt.id, prompt.name, prompt.version, prompt.content),
        )


class PgDocuments(_Repo):
    async def get(self, doc_type: DocType, version: int) -> Document | None:
        row = await self._one(
            "SELECT * FROM documents WHERE doc_type = %s AND version = %s", (doc_type.value, version)
        )
        if row is None:
            return None
        return Document(
            DocType(row["doc_type"]), row["title"], row["version"], row["content"], row["created_at"], row["id"]
        )

    async def add(self, document: Document, chunks: Sequence[Chunk]) -> None:
        await self._c.execute(
            "INSERT INTO documents (id, doc_type, title, version, content, created_at) VALUES (%s, %s, %s, %s, %s, %s)",
            (document.id, document.doc_type.value, document.title, document.version, document.content, document.created_at),
        )
        async with self._c.cursor() as cursor:
            await cursor.executemany(
                "INSERT INTO document_chunks (id, document_id, position, content, embedding, embedding_model) "
                "VALUES (%s, %s, %s, %s, %s::vector, %s)",
                [
                    (chunk.id, chunk.document_id, chunk.position, chunk.content, str(chunk.embedding), chunk.embedding_model)
                    for chunk in chunks
                ],
            )

    async def search(self, embedding: list[float], doc_types: Sequence[DocType], limit: int) -> list[FoundChunk]:
        types = [doc_type.value for doc_type in doc_types] or None
        rows = await self._all(
            "WITH latest AS ("
            "  SELECT DISTINCT ON (doc_type) id, doc_type, title FROM documents ORDER BY doc_type, version DESC"
            ") "
            "SELECT c.id, l.doc_type, l.title, c.content, 1 - (c.embedding <=> %s::vector) AS similarity "
            "FROM document_chunks c JOIN latest l ON l.id = c.document_id "
            "WHERE (%s::text[] IS NULL OR l.doc_type = ANY(%s::text[])) "
            "ORDER BY c.embedding <=> %s::vector LIMIT %s",
            (str(embedding), types, types, str(embedding), limit),
        )
        return [
            FoundChunk(row["id"], DocType(row["doc_type"]), row["title"], row["content"], float(row["similarity"]))
            for row in rows
        ]

    async def fingerprint(self) -> str:
        rows = await self._all(
            "SELECT DISTINCT ON (doc_type) doc_type, version FROM documents ORDER BY doc_type, version DESC"
        )
        joined = ";".join(f"{row['doc_type']}:{row['version']}" for row in rows)
        return hashlib.sha256(joined.encode()).hexdigest()[:16]


class PgUnitOfWork:
    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool
        self._context: Any = None

    async def __aenter__(self) -> Self:
        self._context = self._pool.connection()
        try:
            connection = await self._context.__aenter__()
        except (psycopg.OperationalError, PoolTimeout) as exc:
            raise ServiceUnavailable("database") from exc
        self.connection = connection
        self.requests = PgRequests(connection)
        self.events = PgEvents(connection)
        self.inferences = PgInferences(connection)
        self.deliveries = PgDeliveries(connection)
        self.prompts = PgPrompts(connection)
        self.documents = PgDocuments(connection)
        return self

    async def __aexit__(self, *exc: object) -> None:
        # The pool's connection context commits on success and rolls back on error.
        await self._context.__aexit__(*exc)

    async def try_lock(self, name: str) -> bool:
        cursor = await self.connection.execute("SELECT pg_try_advisory_xact_lock(hashtext(%s)) AS ok", (name,))
        row = await cursor.fetchone()
        return bool(row and row["ok"])  # type: ignore[index]


def pg_uow_factory(pool: AsyncConnectionPool):  # type: ignore[no-untyped-def]
    return lambda: PgUnitOfWork(pool)
