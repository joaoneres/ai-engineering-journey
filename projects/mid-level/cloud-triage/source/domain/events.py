from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from domain.values import Actor, EventType


@dataclass(frozen=True)
class RequestEvent:
    """One line in the history of a request. Never updated nor deleted.

    `details` must never carry the message text.
    """

    request_id: UUID
    event_type: EventType
    actor: Actor
    created_at: datetime
    details: dict[str, Any] = field(default_factory=dict)
    id: UUID = field(default_factory=uuid4)


@dataclass(frozen=True)
class Prompt:
    name: str
    version: int
    content: str
    id: UUID = field(default_factory=uuid4)

    @property
    def label(self) -> str:
        return f"{self.name}_v{self.version}"
