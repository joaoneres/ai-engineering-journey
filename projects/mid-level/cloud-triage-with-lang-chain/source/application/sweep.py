"""Periodic safety routine run by the worker.

- A request in `received` or `processing` for more than 10 minutes goes back
  to the queue if it still has attempts; otherwise it ends in `error`.
- A pending webhook delivery whose next attempt is overdue goes back to the queue.

A database lock makes sure only one worker sweeps at a time.
"""

from dataclasses import dataclass
from datetime import timedelta

from application.finish_request import FinishRequest
from application.logs import log_event
from domain.events import RequestEvent
from domain.ports import Clock, MessageKind, Queue, UnitOfWorkFactory
from domain.request import STALE_PROCESSING_SECONDS
from domain.values import Actor, EventType, RequestStatus
from domain.webhook import STALE_PENDING_SECONDS

STUCK_ERROR = "processing_stuck"


@dataclass
class SweepReport:
    ran: bool = False
    requeued_requests: int = 0
    failed_requests: int = 0
    requeued_deliveries: int = 0


class Sweep:
    def __init__(self, uow: UnitOfWorkFactory, queue: Queue, finish: FinishRequest, clock: Clock) -> None:
        self._uow = uow
        self._queue = queue
        self._finish = finish
        self._clock = clock

    async def execute(self) -> SweepReport:
        report = SweepReport()
        now = self._clock()
        to_fail = []
        async with self._uow() as uow:
            if not await uow.try_lock("cloud-triage-sweep"):
                return report
            report.ran = True
            for request in await uow.requests.list_stale(now - timedelta(seconds=STALE_PROCESSING_SECONDS)):
                if request.status == RequestStatus.PROCESSING and not request.can_retry_processing:
                    to_fail.append(request.id)
                    continue
                # Touch it so the next sweep does not queue it again right away.
                request.updated_at = now
                await uow.requests.save(request)
                await self._queue.publish(MessageKind.PROCESS_REQUEST, request.id)
                await uow.events.add(
                    RequestEvent(
                        request.id,
                        EventType.QUEUED,
                        Actor.WORKER,
                        now,
                        {"reason": f"stale_{request.status.value}"},
                    )
                )
                report.requeued_requests += 1
            for delivery in await uow.deliveries.list_stale_pending(
                now - timedelta(seconds=STALE_PENDING_SECONDS)
            ):
                delivery.next_attempt_at = now
                await uow.deliveries.save(delivery)
                await self._queue.publish(MessageKind.DELIVER_WEBHOOK, delivery.id)
                report.requeued_deliveries += 1
        for request_id in to_fail:
            await self._finish.error(request_id, STUCK_ERROR)
            report.failed_requests += 1
        if report.requeued_requests or report.failed_requests or report.requeued_deliveries:
            log_event(
                "sweep_finished",
                requeued_requests=report.requeued_requests,
                failed_requests=report.failed_requests,
                requeued_deliveries=report.requeued_deliveries,
            )
        return report
