import math
from dataclasses import dataclass, field
from uuid import UUID

from application.logs import log_event
from domain.errors import Conflict, Cooldown, NotFound
from domain.events import RequestEvent
from domain.ports import Clock, MessageKind, Queue, UnitOfWorkFactory
from domain.values import Actor, EventType, RetryFilter
from domain.webhook import MANUAL_RETRY_COOLDOWN_SECONDS, WebhookDelivery


@dataclass
class RetryReport:
    request_id: UUID
    retried: list[dict[str, str]] = field(default_factory=list)
    skipped: list[dict[str, str]] = field(default_factory=list)


class RetryWebhooks:
    """POST /requests/{id}/webhook-retries.

    Resets the selected deliveries and queues them; the worker sends.
    Succeeded deliveries are never resent.
    """

    def __init__(self, uow: UnitOfWorkFactory, queue: Queue, clock: Clock) -> None:
        self._uow = uow
        self._queue = queue
        self._clock = clock

    async def execute(self, request_id: UUID, only: RetryFilter = RetryFilter.FAILED) -> RetryReport:
        now = self._clock()
        report = RetryReport(request_id=request_id)
        selected: list[WebhookDelivery] = []
        async with self._uow() as uow:
            # The row lock makes two simultaneous calls respect the cooldown.
            request = await uow.requests.get(request_id, for_update=True)
            if request is None:
                raise NotFound(str(request_id))
            if not request.is_final:
                raise Conflict(f"request is {request.status.value}, there is no result to send yet")
            last = await uow.events.last_of_type(request_id, EventType.WEBHOOK_RETRY_REQUESTED)
            if last is not None:
                elapsed = (now - last.created_at).total_seconds()
                if elapsed < MANUAL_RETRY_COOLDOWN_SECONDS:
                    raise Cooldown(math.ceil(MANUAL_RETRY_COOLDOWN_SECONDS - elapsed))
            for delivery in await uow.deliveries.list_for_request(request_id):
                if delivery.selected_by(only):
                    previous = delivery.status.value
                    delivery.reset_for_manual_retry(now)
                    await uow.deliveries.save(delivery)
                    selected.append(delivery)
                    report.retried.append({"delivery_id": str(delivery.id), "previous_status": previous})
                else:
                    reason = "already_succeeded" if delivery.status.value == "succeeded" else "not_selected_by_filter"
                    report.skipped.append({"delivery_id": str(delivery.id), "reason": reason})
            await uow.events.add(
                RequestEvent(
                    request_id,
                    EventType.WEBHOOK_RETRY_REQUESTED,
                    Actor.API,
                    now,
                    {"only": only.value, "delivery_ids": [item["delivery_id"] for item in report.retried]},
                )
            )
        # Published after the commit, so the worker sees the reset delivery.
        # If publishing fails, the sweep routine re-queues the pending ones.
        for delivery in selected:
            try:
                await self._queue.publish(MessageKind.DELIVER_WEBHOOK, delivery.id)
            except Exception as exc:
                log_event("webhook_publish_failed", request_id=request_id, delivery_id=delivery.id, error=type(exc).__name__)
        log_event(
            "webhook_retry_requested",
            request_id=request_id,
            only=only,
            retried=len(report.retried),
            skipped=len(report.skipped),
        )
        return report
