import asyncio
from datetime import datetime
from uuid import uuid4

import psycopg
import pytest

from application.catalog import DocumentSource, IngestDocuments, SyncPrompts
from domain.ports import CachedAnswer, MessageKind
from domain.request import Classification, OperatorAnswer
from domain.values import DocType, RequestType, Urgency
from infrastructure.container import utc_now
from infrastructure.redis.limits import LimitExceeded
from interfaces.files import load_documents, load_prompts


async def test_catalog_loads_real_files(container) -> None:  # type: ignore[no-untyped-def]
    c, _ = container
    prompts = await SyncPrompts(c.uow).execute(load_prompts())
    assert set(prompts.added + prompts.unchanged) == {"classify_v1", "answer_v1"}
    docs = await IngestDocuments(c.uow, c.embedder, utc_now).execute(load_documents())
    assert len(docs.added + docs.unchanged) == 4


async def test_search_uses_latest_version_and_filters_by_type(container) -> None:  # type: ignore[no-untyped-def]
    c, _ = container
    await IngestDocuments(c.uow, c.embedder, utc_now).execute(load_documents())
    async with c.uow() as uow:
        before = await uow.documents.fingerprint()
    query = (await c.embedder.embed_query("coleta não realizada motorista não apareceu")).output
    async with c.uow() as uow:
        found = await uow.documents.search(query, [DocType.PICKUP_RULES], 3)
    assert found and all(chunk.doc_type == DocType.PICKUP_RULES for chunk in found)
    assert "Coleta não realizada" in found[0].content

    v2 = DocumentSource(DocType.PICKUP_RULES, "Regras de coleta", 2, "## Coleta não realizada\nNova regra v2.")
    await IngestDocuments(c.uow, c.embedder, utc_now).execute([v2])
    async with c.uow() as uow:
        after = await uow.documents.fingerprint()
        found = await uow.documents.search(query, [DocType.PICKUP_RULES], 5)
    assert after != before
    assert [chunk.content for chunk in found] == ["Regras de coleta\n## Coleta não realizada\nNova regra v2."]


async def test_audit_tables_are_append_only(container) -> None:  # type: ignore[no-untyped-def]
    c, _ = container
    async with c.pool.connection() as connection:
        with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
            await connection.execute("DELETE FROM prompts")


async def test_cache_round_trip_with_expiry(container) -> None:  # type: ignore[no-untyped-def]
    c, _ = container
    value = CachedAnswer(
        Classification(RequestType.DELIVERY, "8870", "Curitiba", datetime(2026, 12, 2).date(), Urgency.HIGH),
        OperatorAnswer("s", "a", True),
    )
    await c.cache.set("k1", value)
    assert await c.cache.get("k1") == value
    assert await c.cache.get("missing") is None
    ttl = await c.redis.ttl("cloud-triage:local:answer:k1")
    assert 3500 < ttl <= 3600


async def test_limits_hold_concurrency_and_per_minute(container) -> None:  # type: ignore[no-untyped-def]
    c, _ = container
    name = f"t-{uuid4()}"
    async with c.limits.concurrency(name, 1):
        with pytest.raises(LimitExceeded):
            async with c.limits.concurrency(name, 1):
                pass
    async with c.limits.concurrency(name, 1):  # released
        pass
    await c.limits.per_minute(name, 2, client="ip")
    await c.limits.per_minute(name, 2, client="ip")
    with pytest.raises(LimitExceeded):
        await c.limits.per_minute(name, 2, client="ip")


async def test_queue_publish_receive_delay_and_dead_letter(container, settings) -> None:  # type: ignore[no-untyped-def]
    c, _ = container
    entity = uuid4()
    await c.queue.publish(MessageKind.PROCESS_REQUEST, entity)
    messages = await c.queue.receive(10, 2)
    mine = [m for m in messages if m.entity_id == entity]
    assert len(mine) == 1 and mine[0].kind == MessageKind.PROCESS_REQUEST
    await c.queue.retry_later(mine[0], 1)
    await asyncio.sleep(1.5)
    again = [m for m in await c.queue.receive(10, 2) if m.entity_id == entity]
    assert again and again[0].receive_count == 2
    await c.queue.dead_letter(again[0])
    dlq = c.queue._client.receive_message(QueueUrl=settings.sqs_dlq_url, WaitTimeSeconds=1)  # noqa: SLF001
    assert any(str(entity) in m["Body"] for m in dlq.get("Messages", []))
    for m in dlq.get("Messages", []):
        c.queue._client.delete_message(QueueUrl=settings.sqs_dlq_url, ReceiptHandle=m["ReceiptHandle"])  # noqa: SLF001
