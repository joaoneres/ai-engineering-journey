from application.logs import log_event
from domain.errors import ServiceUnavailable
from domain.events import RequestEvent
from domain.ports import Clock, MessageKind, Queue, Sanitizer, UnitOfWorkFactory
from domain.request import Request
from domain.values import Actor, EventType


class SubmitRequest:
    """Validates, masks, stores and queues a new message.

    The queue is published inside the database transaction: if the queue is
    down, nothing is stored and the caller gets 503.
    """

    def __init__(
        self, uow: UnitOfWorkFactory, queue: Queue, sanitizer: Sanitizer, clock: Clock
    ) -> None:
        self._uow = uow
        self._queue = queue
        self._sanitizer = sanitizer
        self._clock = clock

    async def execute(self, sender_type: str, message: str) -> Request:
        sender, masked = await self._sanitizer.sanitize_input(sender_type, message)
        now = self._clock()
        request = Request.receive(sender, masked, now)
        async with self._uow() as uow:
            await uow.requests.add(request)
            await uow.events.add(
                RequestEvent(
                    request.id,
                    EventType.RECEIVED,
                    Actor.API,
                    now,
                    {"sender_type": sender.value, "message_length": len(masked)},
                )
            )
            try:
                await self._queue.publish(MessageKind.PROCESS_REQUEST, request.id)
            except Exception as exc:
                log_event("queue_unavailable", request_id=request.id, error=type(exc).__name__)
                raise ServiceUnavailable("queue") from exc
            await uow.events.add(RequestEvent(request.id, EventType.QUEUED, Actor.API, self._clock()))
        log_event("request_received", request_id=request.id, sender_type=sender.value)
        return request
