"""The whole flow with real Postgres, Redis and ElasticMQ, simulated models
and an in-process webhook receiver: API -> queue -> worker -> webhook."""

import asyncio
import hashlib
import hmac
import json
from collections.abc import Awaitable, Callable
from datetime import timedelta

import httpx
import pytest_asyncio

from application.catalog import IngestDocuments, SyncPrompts
from infrastructure.container import utc_now
from interfaces.api.app import create_app
from interfaces.files import load_documents, load_prompts
from interfaces.worker.main import Worker

KEY = "i" * 40
H = {"X-API-Key": KEY}


async def wait_for(check: Callable[[], Awaitable[bool]], timeout: float = 20) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < deadline:
        if await check():
            return
        await asyncio.sleep(0.2)
    raise AssertionError("timed out")


@pytest_asyncio.fixture(scope="module", loop_scope="session")
async def running(container):  # type: ignore[no-untyped-def]
    c, receiver = container
    await SyncPrompts(c.uow).execute(load_prompts())
    await IngestDocuments(c.uow, c.embedder, utc_now).execute(load_documents())
    app = create_app(c.settings, c, prepare=False)
    app.state.container = c
    worker = Worker(c)
    task = asyncio.create_task(worker.run())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://api") as client:
        yield client, c, receiver
    worker.stop()
    await asyncio.wait_for(task, 30)


async def _status(client: httpx.AsyncClient, request_id: str) -> dict:  # type: ignore[type-arg]
    return (await client.get(f"/requests/{request_id}", headers=H)).json()


async def _deliveries(c, request_id: str):  # type: ignore[no-untyped-def]
    from uuid import UUID

    async with c.uow() as uow:
        return await uow.deliveries.list_for_request(UUID(request_id))


async def test_message_is_processed_and_delivered(running) -> None:  # type: ignore[no-untyped-def]
    client, c, receiver = running
    response = await client.post(
        "/requests",
        json={"sender_type": "customer", "message": "Meu pedido 1234 não foi coletado em Campinas. CPF 123.456.789-09"},
        headers=H,
    )
    assert response.status_code == 202
    request_id = response.json()["id"]

    async def delivered() -> bool:
        deliveries = await _deliveries(c, request_id)
        return bool(deliveries) and deliveries[0].status.value == "succeeded"

    await wait_for(delivered)
    body = await _status(client, request_id)
    assert body["status"] == "done"
    assert body["request_type"] == "pickup"
    assert body["extracted"]["order_id"] == "1234" and body["extracted"]["city"] == "Campinas"
    assert body["answer"]["summary"].startswith("[simulado]")

    sent = next(r for r in receiver.received if json.loads(r.content)["request"]["id"] == request_id)
    timestamp = sent.headers["x-cloud-triage-timestamp"]
    signature = hmac.new(b"h" * 32, timestamp.encode() + b"." + sent.content, hashlib.sha256).hexdigest()
    assert sent.headers["x-cloud-triage-signature"] == f"sha256={signature}"
    assert "123.456.789-09" not in sent.content.decode()

    async with c.pool.connection() as connection:
        row = await (await connection.execute("SELECT message FROM requests WHERE id = %s", (request_id,))).fetchone()
        assert row["message"].endswith("CPF [CPF]")
        steps = await (
            await connection.execute(
                "SELECT step FROM inferences WHERE request_id = %s ORDER BY created_at", (request_id,)
            )
        ).fetchall()
        assert [s["step"] for s in steps] == ["classify", "embed_query", "answer"]
        events = await (
            await connection.execute(
                "SELECT event_type FROM request_events WHERE request_id = %s ORDER BY created_at", (request_id,)
            )
        ).fetchall()
        assert [e["event_type"] for e in events][-3:] == ["done", "webhook_queued", "webhook_delivered"]


async def test_repeated_message_comes_from_cache(running) -> None:  # type: ignore[no-untyped-def]
    client, c, _ = running
    message = {"sender_type": "partner", "message": "Pedido 8870 atrasado em Curitiba"}
    first = (await client.post("/requests", json=message, headers=H)).json()["id"]
    await wait_for(lambda: _is_done(client, first))
    second = (await client.post("/requests", json=message, headers=H)).json()["id"]
    await wait_for(lambda: _is_done(client, second))
    async with c.pool.connection() as connection:
        row = await (
            await connection.execute(
                "SELECT answered_from_cache, (SELECT count(*) FROM inferences WHERE request_id = r.id) AS calls "
                "FROM requests r WHERE id = %s",
                (second,),
            )
        ).fetchone()
    assert row["answered_from_cache"] is True and row["calls"] == 0


async def _is_done(client: httpx.AsyncClient, request_id: str) -> bool:
    return (await _status(client, request_id))["status"] == "done"


async def test_failed_webhook_is_scheduled_then_retried_manually(running) -> None:  # type: ignore[no-untyped-def]
    client, c, receiver = running
    receiver.statuses = [503]
    request_id = (
        await client.post("/requests", json={"sender_type": "operator", "message": "Pedido 4410 extraviado"}, headers=H)
    ).json()["id"]

    async def first_attempt_failed() -> bool:
        deliveries = await _deliveries(c, request_id)
        return bool(deliveries) and deliveries[0].attempt_count == 1 and deliveries[0].last_http_status == 503

    await wait_for(first_attempt_failed)
    delivery = (await _deliveries(c, request_id))[0]
    assert delivery.status.value == "pending"
    wait = delivery.next_attempt_at - utc_now()
    assert timedelta(seconds=15) < wait <= timedelta(seconds=37)  # 30 s +/- 20%

    retry = await client.post(f"/requests/{request_id}/webhook-retries?only=pending", headers=H)
    assert retry.status_code == 202 and retry.json()["retried"][0]["previous_status"] == "pending"

    async def delivered() -> bool:
        return (await _deliveries(c, request_id))[0].status.value == "succeeded"

    await wait_for(delivered)
    async with c.pool.connection() as connection:
        attempts = await (
            await connection.execute(
                "SELECT attempt_number, triggered_by, http_status FROM webhook_attempts "
                "WHERE delivery_id = %s ORDER BY attempted_at",
                (delivery.id,),
            )
        ).fetchall()
    assert [(a["triggered_by"], a["http_status"]) for a in attempts] == [("auto", 503), ("manual", 200)]
    again = await client.post(f"/requests/{request_id}/webhook-retries", headers=H)
    assert again.status_code == 429
