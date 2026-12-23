import logging
import random
from collections.abc import Callable
from uuid import UUID

from application.logs import log_event
from application.views import request_view
from domain.events import RequestEvent
from domain.ports import Clock, MessageKind, Queue, UnitOfWorkFactory, WebhookSender
from domain.values import Actor, EventType
from domain.webhook import LEASE_SECONDS, Outcome, classify_outcome, retry_delay_seconds


class DeliverWebhook:
    """Sends the final result of a request to the configured URL.

    At-least-once: the receiver may get the same delivery twice and should
    drop repeats by the delivery id header.
    """

    def __init__(
        self,
        uow: UnitOfWorkFactory,
        queue: Queue,
        sender: WebhookSender,
        clock: Clock,
        environment: str,
        jitter: Callable[[], float] = lambda: random.uniform(-1.0, 1.0),
    ) -> None:
        self._uow = uow
        self._queue = queue
        self._sender = sender
        self._clock = clock
        self._environment = environment
        self._jitter = jitter

    async def execute(self, delivery_id: UUID) -> Outcome | None:
        now = self._clock()
        async with self._uow() as uow:
            delivery = await uow.deliveries.claim(delivery_id, now, LEASE_SECONDS)
            if delivery is None:
                log_event("webhook_skipped", delivery_id=delivery_id, reason="not_due_or_not_pending")
                return None
            attempt, trigger = delivery.begin_attempt(now)
            await uow.deliveries.save(delivery)
            request = await uow.requests.get(delivery.request_id)
        assert request is not None

        payload = {"delivery_id": str(delivery.id), "attempt": attempt, "request": request_view(request)}
        result = await self._sender.send(
            delivery.target_url, delivery_id=delivery.id, attempt=attempt, payload=payload
        )
        outcome = classify_outcome(result.http_status)
        error = result.error or (f"http {result.http_status}" if outcome != Outcome.SUCCESS else None)

        finished = self._clock()
        delay = 0
        has_next = False
        async with self._uow() as uow:
            current = await uow.deliveries.get(delivery.id)
            assert current is not None
            await uow.deliveries.add_attempt(
                delivery_id=current.id,
                attempt_number=attempt,
                triggered_by=trigger.value,
                http_status=result.http_status,
                error=error,
                duration_ms=result.duration_ms,
                attempted_at=now,
            )
            details = {
                "delivery_id": str(current.id),
                "attempt": attempt,
                "http_status": result.http_status,
            }
            if outcome == Outcome.SUCCESS:
                assert result.http_status is not None
                current.succeed(result.http_status, finished)
                await uow.events.add(
                    RequestEvent(current.request_id, EventType.WEBHOOK_DELIVERED, Actor.WORKER, finished, details)
                )
            elif outcome == Outcome.FAIL:
                current.fail_permanently(result.http_status, error or "rejected")
                await uow.events.add(
                    RequestEvent(current.request_id, EventType.WEBHOOK_FAILED, Actor.WORKER, finished, details)
                )
            else:
                delay = retry_delay_seconds(
                    attempt, retry_after=result.retry_after_seconds, jitter=self._jitter()
                )
                has_next = current.fail_temporarily(result.http_status, error or "error", finished, delay)
                if not has_next:
                    await uow.events.add(
                        RequestEvent(
                            current.request_id, EventType.WEBHOOK_EXHAUSTED, Actor.WORKER, finished, details
                        )
                    )
            await uow.deliveries.save(current)

        self._log(current.request_id, current.id, attempt, trigger.value, outcome, result.http_status,
                  result.duration_ms, error, has_next, delay)
        if has_next:
            await self._queue.publish(MessageKind.DELIVER_WEBHOOK, current.id, delay_seconds=delay)
        return outcome

    def _log(self, request_id, delivery_id, attempt, trigger, outcome, http_status, duration_ms,  # type: ignore[no-untyped-def]
             error, has_next, delay) -> None:
        common = dict(
            request_id=request_id,
            delivery_id=delivery_id,
            attempt=attempt,
            triggered_by=trigger,
            http_status=http_status,
            duration_ms=duration_ms,
        )
        if outcome == Outcome.SUCCESS:
            log_event("webhook_delivered", **common)
        elif outcome == Outcome.FAIL:
            log_event("webhook_failed", level=logging.WARNING, error=error, **common)
        elif has_next:
            log_event("webhook_retry_scheduled", level=logging.WARNING, error=error, delay_seconds=delay, **common)
        else:
            # Field `alert` feeds the CloudWatch metric filter and alarm.
            log_event(
                "webhook_exhausted",
                level=logging.ERROR,
                environment=self._environment,
                alert=True,
                error=error,
                **common,
            )
