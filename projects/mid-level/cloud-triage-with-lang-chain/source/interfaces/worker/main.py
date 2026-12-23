"""Queue consumer.

Receives process_request and deliver_webhook messages, keeps each message
invisible while it is being worked on, and runs the sweep routine every
minute. Stops cleanly on SIGTERM (ECS sends it before stopping a task).
"""

import asyncio
import contextlib
import logging
import signal

from application.catalog import IngestDocuments, SyncPrompts
from application.deliver_webhook import DeliverWebhook
from application.finish_request import FinishRequest
from application.logs import log_event
from application.process_request import Outcome, ProcessRequest
from application.sweep import Sweep
from domain.ports import MessageKind, QueueMessage
from infrastructure.container import Container, build_container, utc_now
from infrastructure.logging_json import configure_logging
from infrastructure.postgres.pool import migrate
from infrastructure.settings import Settings, get_settings
from interfaces.files import load_documents, load_prompts

HEARTBEAT_SECONDS = 30
# A message whose request is not committed yet is tried again a few times.
NOT_FOUND_RECEIVES = 4
NOT_FOUND_DELAY_SECONDS = 2


class Worker:
    def __init__(self, container: Container) -> None:
        self.c = container
        s = container.settings
        finish = FinishRequest(container.uow, container.queue, utc_now, s.webhook_url)
        self.process = ProcessRequest(
            container.uow, container.llm, container.embedder, container.cache, container.sanitizer, finish, utc_now
        )
        self.deliver = DeliverWebhook(container.uow, container.queue, container.webhook_sender, utc_now, s.environment)
        self.sweep = Sweep(container.uow, container.queue, finish, utc_now)
        self._stopping = asyncio.Event()
        self._slots = asyncio.Semaphore(s.worker_concurrency)
        self._tasks: set[asyncio.Task[None]] = set()

    def stop(self) -> None:
        self._stopping.set()

    async def run(self) -> None:
        sweeper = asyncio.create_task(self._sweep_loop())
        try:
            while not self._stopping.is_set():
                free = self._free_slots()
                if free == 0:
                    await asyncio.sleep(0.2)
                    continue
                try:
                    messages = await self.c.queue.receive(max_messages=free, wait_seconds=10)
                except Exception as exc:
                    log_event("queue_receive_failed", level=logging.ERROR, error=type(exc).__name__)
                    await asyncio.sleep(5)
                    continue
                for message in messages:
                    await self._slots.acquire()
                    task = asyncio.create_task(self._handle(message))
                    self._tasks.add(task)
                    task.add_done_callback(self._tasks.discard)
        finally:
            sweeper.cancel()
            if self._tasks:
                await asyncio.gather(*self._tasks, return_exceptions=True)

    def _free_slots(self) -> int:
        return self._slots._value  # noqa: SLF001

    async def _handle(self, message: QueueMessage) -> None:
        heartbeat = asyncio.create_task(self._heartbeat(message))
        try:
            if message.kind == MessageKind.PROCESS_REQUEST:
                result = await self.process.execute(message.entity_id)
                if result.outcome == Outcome.RETRY:
                    await self.c.queue.retry_later(message, result.delay_seconds)
                elif result.outcome == Outcome.NOT_FOUND and message.receive_count < NOT_FOUND_RECEIVES:
                    await self.c.queue.retry_later(message, NOT_FOUND_DELAY_SECONDS)
                elif result.outcome == Outcome.FAILED:
                    await self.c.queue.dead_letter(message)
                else:
                    await self.c.queue.ack(message)
            else:
                await self.deliver.execute(message.entity_id)
                await self.c.queue.ack(message)
        except Exception as exc:
            # Left in the queue: it comes back after the visibility timeout,
            # and after a few failed receives the queue moves it to the DLQ.
            log_event(
                "message_failed",
                level=logging.ERROR,
                kind=message.kind,
                entity_id=message.entity_id,
                receive_count=message.receive_count,
                error=type(exc).__name__,
            )
        finally:
            heartbeat.cancel()
            self._slots.release()

    async def _heartbeat(self, message: QueueMessage) -> None:
        with contextlib.suppress(asyncio.CancelledError):
            while True:
                await asyncio.sleep(HEARTBEAT_SECONDS)
                try:
                    await self.c.queue.extend(message, self.c.settings.sqs_visibility_seconds)
                except Exception as exc:
                    log_event("heartbeat_failed", level=logging.WARNING, error=type(exc).__name__)

    async def _sweep_loop(self) -> None:
        with contextlib.suppress(asyncio.CancelledError):
            while True:
                try:
                    await self.sweep.execute()
                except Exception as exc:
                    log_event("sweep_failed", level=logging.ERROR, error=type(exc).__name__)
                await asyncio.sleep(self.c.settings.sweep_interval_seconds)


async def prepare(container: Container, settings: Settings) -> None:
    await migrate(settings.database_conninfo)
    await container.open()
    await SyncPrompts(container.uow).execute(load_prompts())
    await IngestDocuments(container.uow, container.embedder, utc_now).execute(load_documents())


async def run(settings: Settings) -> None:
    container = build_container(settings)
    await prepare(container, settings)
    worker = Worker(container)
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, worker.stop)
    log_event("worker_started", environment=settings.environment, concurrency=settings.worker_concurrency)
    try:
        await worker.run()
    finally:
        await container.close()
        log_event("worker_stopped")


def main() -> None:
    settings = get_settings()
    configure_logging(settings.environment, "worker", settings.log_level)
    asyncio.run(run(settings))


if __name__ == "__main__":
    main()
