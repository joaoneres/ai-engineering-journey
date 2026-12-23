"""Moves a request to its final state and schedules the webhook.

Shared by the processing flow and by the sweep routine.
"""

from uuid import UUID

from application.logs import log_event
from domain.events import RequestEvent
from domain.ports import Clock, MessageKind, Queue, UnitOfWorkFactory
from domain.request import Classification, OperatorAnswer
from domain.values import Actor, EventType
from domain.webhook import WebhookDelivery


class FinishRequest:
    def __init__(
        self, uow: UnitOfWorkFactory, queue: Queue, clock: Clock, webhook_url: str
    ) -> None:
        self._uow = uow
        self._queue = queue
        self._clock = clock
        self._webhook_url = webhook_url

    async def done(
        self,
        request_id: UUID,
        classification: Classification,
        answer: OperatorAnswer,
        *,
        from_cache: bool,
    ) -> None:
        now = self._clock()
        async with self._uow() as uow:
            request = await uow.requests.get(request_id, for_update=True)
            if request is None or request.is_final:
                return
            request.complete(classification, answer, now, from_cache=from_cache)
            await uow.requests.save(request)
            if from_cache:
                await uow.events.add(
                    RequestEvent(request_id, EventType.ANSWER_SERVED_FROM_CACHE, Actor.WORKER, now)
                )
            await uow.events.add(
                RequestEvent(
                    request_id,
                    EventType.DONE,
                    Actor.WORKER,
                    now,
                    {"request_type": classification.request_type.value, "from_cache": from_cache},
                )
            )
            delivery = await self._schedule_webhook(uow, request_id, now)
        log_event(
            "request_done",
            request_id=request_id,
            request_type=classification.request_type,
            from_cache=from_cache,
            needs_human=answer.needs_human,
        )
        await self._publish(delivery)

    async def error(self, request_id: UUID, error_code: str) -> None:
        now = self._clock()
        async with self._uow() as uow:
            request = await uow.requests.get(request_id, for_update=True)
            if request is None or request.is_final:
                return
            request.fail(error_code, now)
            await uow.requests.save(request)
            await uow.events.add(
                RequestEvent(request_id, EventType.ERROR, Actor.WORKER, now, {"error": error_code})
            )
            delivery = await self._schedule_webhook(uow, request_id, now)
        log_event("request_error", request_id=request_id, error=error_code)
        await self._publish(delivery)

    async def _schedule_webhook(self, uow, request_id: UUID, now) -> WebhookDelivery:  # type: ignore[no-untyped-def]
        delivery = WebhookDelivery.create(request_id, self._webhook_url, now)
        await uow.deliveries.add(delivery)
        await uow.events.add(
            RequestEvent(
                request_id, EventType.WEBHOOK_QUEUED, Actor.WORKER, now, {"delivery_id": str(delivery.id)}
            )
        )
        return delivery

    async def _publish(self, delivery: WebhookDelivery) -> None:
        # Published after the commit. If this fails, the sweep routine re-queues
        # the pending delivery.
        try:
            await self._queue.publish(MessageKind.DELIVER_WEBHOOK, delivery.id)
        except Exception as exc:
            log_event(
                "webhook_publish_failed",
                request_id=delivery.request_id,
                delivery_id=delivery.id,
                error=type(exc).__name__,
            )
