import uuid

import pytest

from application.deliver_webhook import DeliverWebhook
from application.finish_request import FinishRequest
from application.process_request import ProcessRequest
from application.retry_webhooks import RetryWebhooks
from application.submit_request import SubmitRequest
from application.sweep import Sweep
from domain.document import FoundChunk
from domain.events import Prompt
from domain.values import DocType
from infrastructure.sanitizer.sanitizers import InProcessSanitizer
from tests.unit.fakes import (
    Clock,
    FakeCache,
    FakeEmbedder,
    FakeLlm,
    FakeQueue,
    FakeSender,
    FakeUow,
    Store,
)

WEBHOOK_URL = "https://receiver.example/webhook"


class World:
    def __init__(self) -> None:
        self.store = Store()
        self.store.prompts += [Prompt("classify", 1, "classifique"), Prompt("answer", 1, "responda")]
        self.store.search_result = [
            FoundChunk(
                chunk_id=uuid.uuid4(),
                doc_type=DocType.PICKUP_RULES,
                title="Regras de coleta",
                content="## Coleta não realizada\nReagendar no próximo dia útil.",
                similarity=0.8,
            )
        ]
        self.clock = Clock()
        self.queue = FakeQueue()
        self.cache = FakeCache()
        self.llm = FakeLlm()
        self.embedder = FakeEmbedder()
        self.sender = FakeSender()
        self.uow_instance = FakeUow(self.store)
        self.uow = lambda: self.uow_instance
        self.sanitizer = InProcessSanitizer()
        self.finish = FinishRequest(self.uow, self.queue, self.clock, WEBHOOK_URL)
        self.submit = SubmitRequest(self.uow, self.queue, self.sanitizer, self.clock)
        self.process = ProcessRequest(
            self.uow, self.llm, self.embedder, self.cache, self.sanitizer, self.finish, self.clock
        )
        self.deliver = DeliverWebhook(self.uow, self.queue, self.sender, self.clock, "test", jitter=lambda: 0.0)
        self.retry = RetryWebhooks(self.uow, self.queue, self.clock)
        self.sweep = Sweep(self.uow, self.queue, self.finish, self.clock)

    def events(self, request_id):  # type: ignore[no-untyped-def]
        return [e.event_type.value for e in self.store.events if e.request_id == request_id]


@pytest.fixture
def world() -> World:
    return World()
