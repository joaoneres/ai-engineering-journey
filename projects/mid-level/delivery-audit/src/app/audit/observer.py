from dataclasses import dataclass

from app.audit.store import CassandraAuditStore


@dataclass(frozen=True)
class AuditEvent:
    entity_id: str
    kind: str
    actor: str
    before: str
    after: str


class AuditObserver:
    """Notifies Cassandra after the relational commit. The store stays inside."""

    def __init__(self, store=None) -> None:
        self._store = store if store is not None else CassandraAuditStore()

    def on_approved(self, event: AuditEvent) -> None:
        self._store.append(event)

    def events_for(self, entity_id: str) -> list:
        return self._store.list_for(entity_id)
