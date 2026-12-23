from datetime import timedelta

import pytest

from application.catalog import DocumentSource, IngestDocuments, PromptSource, SyncPrompts, VersionConflict
from application.process_request import Outcome as ProcessOutcome
from domain.errors import Conflict, Cooldown, InvalidInput, ModelCallError, NotFound, ServiceUnavailable
from domain.ports import MessageKind, SendResult
from domain.values import DeliveryStatus, DocType, RequestStatus, RetryFilter
from domain.webhook import Outcome
from tests.unit.conftest import WEBHOOK_URL, World


async def _done_request(world: World):  # type: ignore[no-untyped-def]
    request = await world.submit.execute("customer", "Pedido 1234 não coletado em Campinas")
    result = await world.process.execute(request.id)
    assert result.outcome == ProcessOutcome.DONE
    return request


# --- submit -----------------------------------------------------------------


async def test_submit_masks_stores_and_queues(world: World) -> None:
    request = await world.submit.execute("customer", "pedido 1 telefone (11) 98765-4321")
    stored = world.store.requests[request.id]
    assert stored.message == "pedido 1 telefone [TELEFONE]"
    assert stored.status == RequestStatus.RECEIVED
    assert world.queue.published == [(MessageKind.PROCESS_REQUEST, request.id, 0)]
    assert world.events(request.id) == ["received", "queued"]
    assert "message" not in world.store.events[0].details


async def test_submit_refuses_invalid_input(world: World) -> None:
    with pytest.raises(InvalidInput):
        await world.submit.execute("robot", "oi")
    assert world.store.requests == {}


async def test_submit_with_queue_down_is_unavailable(world: World) -> None:
    world.queue.fail = True
    with pytest.raises(ServiceUnavailable):
        await world.submit.execute("customer", "oi")


# --- process ----------------------------------------------------------------


async def test_process_runs_two_calls_and_one_embedding(world: World) -> None:
    request = await _done_request(world)
    stored = world.store.requests[request.id]
    assert stored.status == RequestStatus.DONE
    assert stored.classification.order_id == "1234"
    assert [i.step.value for i in world.store.inferences] == ["classify", "embed_query", "answer"]
    assert all(i.request_id == request.id for i in world.store.inferences)
    classify = world.store.inferences[0]
    assert classify.prompt_id is not None and classify.estimated_cost is not None
    assert world.store.inferences[1].prompt_id is None
    assert len(world.store.sources) == 1
    assert "Reagendar no próximo dia útil" in world.llm.last_answer_input
    assert world.events(request.id) == [
        "received", "queued", "processing_started",
        "inference_completed", "inference_completed", "inference_completed",
        "done", "webhook_queued",
    ]
    delivery = next(iter(world.store.deliveries.values()))
    assert delivery.target_url == WEBHOOK_URL and delivery.status == DeliveryStatus.PENDING
    assert (MessageKind.DELIVER_WEBHOOK, delivery.id, 0) in world.queue.published


async def test_second_identical_message_is_served_from_cache(world: World) -> None:
    await _done_request(world)
    calls_before = list(world.llm.calls)
    second = await _done_request(world)
    assert world.llm.calls == calls_before
    stored = world.store.requests[second.id]
    assert stored.answered_from_cache is True
    assert "answer_served_from_cache" in world.events(second.id)


async def test_new_document_version_invalidates_cache(world: World) -> None:
    await _done_request(world)
    from domain.document import Document

    doc = Document(DocType.PICKUP_RULES, "Regras", 2, "## x\ny", world.clock())
    world.store.documents[doc.id] = doc
    calls_before = len(world.llm.calls)
    await _done_request(world)
    assert len(world.llm.calls) == calls_before + 2


async def test_broken_cache_does_not_fail_the_request(world: World) -> None:
    world.cache.broken = True
    await _done_request(world)


async def test_done_request_is_ignored(world: World) -> None:
    request = await _done_request(world)
    calls = len(world.llm.calls)
    result = await world.process.execute(request.id)
    assert result.outcome == ProcessOutcome.IGNORED
    assert len(world.llm.calls) == calls


async def test_unknown_request_reports_not_found(world: World) -> None:
    from uuid import uuid4

    assert (await world.process.execute(uuid4())).outcome == ProcessOutcome.NOT_FOUND


async def test_temporary_error_retries_then_fails_after_three_attempts(world: World) -> None:
    request = await world.submit.execute("customer", "pedido 1")
    world.llm.errors = [ModelCallError("model_timeout", temporary=True) for _ in range(3)]
    first = await world.process.execute(request.id)
    second = await world.process.execute(request.id)
    assert first.outcome == second.outcome == ProcessOutcome.RETRY
    assert second.delay_seconds > first.delay_seconds
    assert world.store.requests[request.id].status == RequestStatus.PROCESSING
    third = await world.process.execute(request.id)
    assert third.outcome == ProcessOutcome.FAILED
    stored = world.store.requests[request.id]
    assert stored.status == RequestStatus.ERROR and stored.error_code == "model_timeout"
    failed = [i for i in world.store.inferences if i.status.value == "failed"]
    assert [i.attempt for i in failed] == [1, 2, 3]
    assert len(world.store.deliveries) == 1  # the webhook also reports errors


async def test_invalid_output_fails_at_once(world: World) -> None:
    request = await world.submit.execute("customer", "pedido 1")
    world.llm.errors = [ModelCallError("invalid_model_output", temporary=False)]
    result = await world.process.execute(request.id)
    assert result.outcome == ProcessOutcome.FAILED
    assert world.store.requests[request.id].error_code == "invalid_model_output"


async def test_no_rule_found_requires_a_human(world: World) -> None:
    world.store.search_result = []
    request = await _done_request(world)
    assert world.store.requests[request.id].answer.needs_human is True
    assert "Nenhum trecho" in world.llm.last_answer_input


# --- webhook delivery -------------------------------------------------------


async def test_delivery_succeeds_and_is_signed_payload(world: World) -> None:
    request = await _done_request(world)
    delivery_id = next(iter(world.store.deliveries))
    assert await world.deliver.execute(delivery_id) == Outcome.SUCCESS
    sent = world.sender.sent[0]
    assert sent["payload"]["request"]["id"] == str(request.id)
    assert sent["payload"]["delivery_id"] == str(delivery_id)
    assert world.store.deliveries[delivery_id].status == DeliveryStatus.SUCCEEDED
    assert world.store.attempts[0]["triggered_by"] == "auto"
    assert world.events(request.id)[-1] == "webhook_delivered"


async def test_delivery_retries_with_retry_after_and_exhausts(world: World) -> None:
    request = await _done_request(world)
    delivery_id = next(iter(world.store.deliveries))
    world.sender.results = [SendResult(503, None, 5, retry_after_seconds=200)] + [SendResult(None, "timeout", 10000)] * 4
    delays = []
    for _ in range(5):
        outcome = await world.deliver.execute(delivery_id)
        assert outcome == Outcome.RETRY
        delivery = world.store.deliveries[delivery_id]
        if delivery.status == DeliveryStatus.PENDING:
            delays.append(world.queue.published[-1][2])
            world.clock.advance(world.queue.published[-1][2])
    assert delays == [200, 120, 300, 900]
    delivery = world.store.deliveries[delivery_id]
    assert delivery.status == DeliveryStatus.EXHAUSTED and delivery.attempt_count == 5
    assert world.events(request.id)[-1] == "webhook_exhausted"
    assert len(world.store.attempts) == 5


async def test_delivery_4xx_fails_without_retry(world: World) -> None:
    await _done_request(world)
    delivery_id = next(iter(world.store.deliveries))
    world.sender.results = [SendResult(404, None, 5)]
    published = len(world.queue.published)
    assert await world.deliver.execute(delivery_id) == Outcome.FAIL
    assert world.store.deliveries[delivery_id].status == DeliveryStatus.FAILED
    assert len(world.queue.published) == published


async def test_early_or_duplicate_message_is_skipped(world: World) -> None:
    await _done_request(world)
    delivery_id = next(iter(world.store.deliveries))
    world.sender.results = [SendResult(503, None, 5)]
    await world.deliver.execute(delivery_id)
    assert await world.deliver.execute(delivery_id) is None  # next attempt is 30 s away
    assert len(world.sender.sent) == 1


# --- manual retry -----------------------------------------------------------


async def test_manual_retry_resends_failed_by_default(world: World) -> None:
    request = await _done_request(world)
    delivery_id = next(iter(world.store.deliveries))
    world.sender.results = [SendResult(404, None, 5)]
    await world.deliver.execute(delivery_id)
    report = await world.retry.execute(request.id)
    assert report.retried == [{"delivery_id": str(delivery_id), "previous_status": "failed"}]
    delivery = world.store.deliveries[delivery_id]
    assert delivery.status == DeliveryStatus.PENDING and delivery.manual_retry_count == 1
    assert await world.deliver.execute(delivery_id) == Outcome.SUCCESS
    assert world.store.attempts[-1]["triggered_by"] == "manual"
    assert "webhook_retry_requested" in world.events(request.id)


async def test_manual_retry_filter_and_never_succeeded(world: World) -> None:
    request = await _done_request(world)
    delivery_id = next(iter(world.store.deliveries))
    await world.deliver.execute(delivery_id)  # succeeds
    report = await world.retry.execute(request.id, RetryFilter.FAILED)
    assert report.retried == []
    assert report.skipped == [{"delivery_id": str(delivery_id), "reason": "already_succeeded"}]


async def test_manual_retry_only_pending(world: World) -> None:
    request = await _done_request(world)
    report = await world.retry.execute(request.id, RetryFilter.PENDING)
    assert report.retried[0]["previous_status"] == "pending"


async def test_manual_retry_cooldown_of_one_minute(world: World) -> None:
    request = await _done_request(world)
    await world.retry.execute(request.id)
    world.clock.advance(30)
    with pytest.raises(Cooldown) as info:
        await world.retry.execute(request.id)
    assert info.value.retry_after_seconds == 30
    world.clock.advance(31)
    await world.retry.execute(request.id)


async def test_manual_retry_while_processing_conflicts(world: World) -> None:
    request = await world.submit.execute("customer", "pedido 1")
    with pytest.raises(Conflict):
        await world.retry.execute(request.id)


async def test_manual_retry_unknown_request(world: World) -> None:
    from uuid import uuid4

    with pytest.raises(NotFound):
        await world.retry.execute(uuid4())


# --- sweep ------------------------------------------------------------------


async def test_sweep_requeues_stale_received_and_fails_stuck_processing(world: World) -> None:
    stale = await world.submit.execute("customer", "pedido 1")
    stuck = await world.submit.execute("customer", "pedido 2")
    record = world.store.requests[stuck.id]
    record.status = RequestStatus.PROCESSING
    record.processing_attempts = 3
    world.queue.published.clear()
    world.clock.advance(11 * 60)
    report = await world.sweep.execute()
    assert report.requeued_requests == 1 and report.failed_requests == 1
    assert (MessageKind.PROCESS_REQUEST, stale.id, 0) in world.queue.published
    assert world.store.requests[stuck.id].error_code == "processing_stuck"
    # Touched: not queued again on the next sweep.
    world.queue.published.clear()
    world.clock.advance(60)
    await world.sweep.execute()
    assert all(item[1] != stale.id for item in world.queue.published)


async def test_sweep_requeues_overdue_pending_delivery(world: World) -> None:
    await _done_request(world)
    delivery_id = next(iter(world.store.deliveries))
    world.clock.advance(timedelta(minutes=5).total_seconds())
    report = await world.sweep.execute()
    assert report.requeued_deliveries == 1
    assert world.queue.published[-1] == (MessageKind.DELIVER_WEBHOOK, delivery_id, 0)


async def test_sweep_skips_when_another_worker_holds_the_lock(world: World) -> None:
    world.uow_instance.locked = True
    assert (await world.sweep.execute()).ran is False


# --- catalog ----------------------------------------------------------------


async def test_prompts_are_immutable_per_version(world: World) -> None:
    sync = SyncPrompts(world.uow)
    report = await sync.execute([PromptSource("classify", 1, "classifique"), PromptSource("classify", 2, "novo")])
    assert report.added == ["classify_v2"] and report.unchanged == ["classify_v1"]
    with pytest.raises(VersionConflict):
        await sync.execute([PromptSource("classify", 1, "texto alterado")])


async def test_ingest_chunks_embeds_and_records_cost(world: World) -> None:
    ingest = IngestDocuments(world.uow, world.embedder, world.clock)
    source = DocumentSource(DocType.PICKUP_RULES, "Regras de coleta", 1, "# R\n\n## A\na\n\n## B\nb")
    report = await ingest.execute([source])
    assert report.added == ["pickup_rules_v1"] and report.chunks == 2
    assert world.embedder.batches == [2]
    assert world.store.inferences[-1].step.value == "embed_documents"
    assert (await ingest.execute([source])).unchanged == ["pickup_rules_v1"]
    with pytest.raises(VersionConflict):
        await ingest.execute([DocumentSource(DocType.PICKUP_RULES, "Regras de coleta", 1, "## mudou\nx")])
