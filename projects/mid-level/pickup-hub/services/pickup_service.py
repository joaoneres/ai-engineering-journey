"""Coordinates pickup use cases. It receives its dependencies. It does not build them."""

from __future__ import annotations

from dataclasses import dataclass

from domain.contracts import PickupObserver, PickupRepository
from factory.pickup_factory import PickupFactory
from domain.pickup import Pickup
from domain.pickup_dto import PickupDTO
from domain.values import PickupScope, PickupStatus, StrategyName, Urgency

_FILTER_FIELDS = ("status", "city", "urgency", "cargo_type", "origin", "destination")


@dataclass(frozen=True)
class PickupSummary:
    """Counts used by the operational summary."""

    total: int
    by_status: dict[PickupStatus, int]


class PickupService:
    """Create, list, filter, update, delete, and summarize pickups."""

    def __init__(
        self,
        repository: PickupRepository,
        factory: PickupFactory,
        observers: list[PickupObserver],
    ) -> None:
        self._repository = repository
        self._factory = factory
        self._observers = list(observers)

    def create(
        self,
        dto: PickupDTO,
        strategy_name: StrategyName = StrategyName.URGENCY,
    ) -> Pickup:
        """Ask the factory method for this scope, store the pickup, then publish events."""
        pickup = self._factory.for_scope(dto.scope).create(dto, strategy_name)
        stored = self._repository.add(pickup)
        self._publish(stored.pull_events())
        return stored

    def list_all(self) -> list[Pickup]:
        """Return every stored pickup."""
        return self._repository.list_all()

    def filter_by(self, field: str, value: str) -> list[Pickup]:
        """Filter by one allowed field."""
        field_name = field.strip().lower()
        if field_name not in _FILTER_FIELDS:
            allowed = ", ".join(_FILTER_FIELDS)
            raise ValueError(f"Invalid filter. Use: {allowed}.")
        text = value.strip()
        if not text:
            raise ValueError("Filter value is required.")
        if field_name == "status":
            text = PickupStatus.parse(text).value
        if field_name == "urgency":
            text = Urgency.parse(text).value
        return self._repository.filter_by(field_name, text)

    def update_status(self, pickup_id: int, new_status: PickupStatus) -> Pickup:
        """Ask the aggregate to change status, then persist and publish its events."""
        pickup = self._require(pickup_id)
        pickup.change_status(new_status)
        self._repository.save(pickup)
        self._publish(pickup.pull_events())
        return pickup

    def delete(self, pickup_id: int) -> None:
        """Remove an existing pickup."""
        self._require(pickup_id)
        if not self._repository.delete(pickup_id):
            raise LookupError(f"Pickup {pickup_id} was not found.")

    def summary(self) -> PickupSummary:
        """Count pickups by status."""
        by_status = self._repository.count_by_status()
        for status in PickupStatus:
            by_status.setdefault(status, 0)
        return PickupSummary(total=sum(by_status.values()), by_status=by_status)

    def strategy_names(self, scope: PickupScope = PickupScope.NATIONAL) -> tuple[StrategyName, ...]:
        """Names the caller can pass to create for this scope."""
        return self._factory.for_scope(scope).strategy_names()

    def notifier_count(self) -> int:
        """How many observers are wired to created and updated events."""
        return len(self._observers)

    def _publish(self, events: list) -> None:
        """Hand domain events to observers. The aggregate does not know those classes."""
        for event in events:
            for observer in self._observers:
                observer.on_event(event.name, event.pickup)

    def _require(self, pickup_id: int) -> Pickup:
        pickup = self._repository.get(pickup_id)
        if pickup is None:
            raise LookupError(f"Pickup {pickup_id} was not found.")
        return pickup
