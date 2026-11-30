"""Pickup aggregate. Status changes and identity assignment go through this type."""

from __future__ import annotations

from datetime import datetime

from domain.events import PickupCreated, PickupStatusChanged
from domain.values import PickupScope, PickupStatus, Urgency

_TRANSITIONS: dict[PickupStatus, set[PickupStatus]] = {
    PickupStatus.PENDING: {PickupStatus.IN_TRANSIT, PickupStatus.CANCELED},
    PickupStatus.IN_TRANSIT: {PickupStatus.COLLECTED, PickupStatus.CANCELED},
    PickupStatus.COLLECTED: set(),
    PickupStatus.CANCELED: set(),
}


class Pickup:
    """Aggregate root for one pickup. Callers cannot assign status or id from outside."""

    def __init__(
        self,
        origin: str,
        destination: str,
        cargo_type: str,
        urgency: Urgency,
        city: str,
        country: str,
        scope: PickupScope,
        status: PickupStatus,
        priority: int,
        created_at: datetime,
        pickup_id: int | None = None,
    ) -> None:
        self._id = pickup_id
        self.origin = origin
        self.destination = destination
        self.cargo_type = cargo_type
        self.urgency = urgency
        self.city = city
        self.country = country
        self.scope = scope
        self._status = status
        self.priority = priority
        self.created_at = created_at
        self._events: list[PickupCreated | PickupStatusChanged] = []

    @classmethod
    def open(
        cls,
        origin: str,
        destination: str,
        cargo_type: str,
        urgency: Urgency,
        city: str,
        country: str,
        scope: PickupScope,
        priority: int,
        created_at: datetime,
    ) -> Pickup:
        """Open a new pickup. The only initial status is pending, and that records PickupCreated."""
        pickup = cls(
            origin=origin,
            destination=destination,
            cargo_type=cargo_type,
            urgency=urgency,
            city=city,
            country=country,
            scope=scope,
            status=PickupStatus.PENDING,
            priority=priority,
            created_at=created_at,
        )
        pickup._record(PickupCreated(pickup))
        return pickup

    @classmethod
    def reconstitute(
        cls,
        origin: str,
        destination: str,
        cargo_type: str,
        urgency: Urgency,
        city: str,
        country: str,
        scope: PickupScope,
        status: PickupStatus,
        priority: int,
        created_at: datetime,
        pickup_id: int,
    ) -> Pickup:
        """Rebuild a stored pickup. This does not emit a domain event."""
        return cls(
            origin=origin,
            destination=destination,
            cargo_type=cargo_type,
            urgency=urgency,
            city=city,
            country=country,
            scope=scope,
            status=status,
            priority=priority,
            created_at=created_at,
            pickup_id=pickup_id,
        )

    @property
    def id(self) -> int | None:
        """Database identity. Assigned once, by the repository, after insert."""
        return self._id

    @property
    def status(self) -> PickupStatus:
        """Current status. Change it with change_status."""
        return self._status

    def assign_id(self, pickup_id: int) -> None:
        """Let the repository attach the generated id a single time."""
        if self._id is not None:
            raise ValueError("Pickup id is already assigned.")
        if pickup_id <= 0:
            raise ValueError("Pickup id must be positive.")
        self._id = pickup_id

    def change_status(self, new_status: PickupStatus) -> None:
        """Move to a new status when the transition is allowed, and record PickupStatusChanged."""
        if new_status == self._status:
            raise ValueError(f"Pickup is already {new_status.value}.")
        allowed = _TRANSITIONS[self._status]
        if new_status not in allowed:
            raise ValueError(
                f"Cannot change status from {self._status.value} to {new_status.value}."
            )
        old_status = self._status
        self._status = new_status
        self._record(PickupStatusChanged(self, old_status, new_status))

    def pull_events(self) -> list[PickupCreated | PickupStatusChanged]:
        """Hand the recorded events to the application and clear the aggregate."""
        events = list(self._events)
        self._events.clear()
        return events

    def _record(self, event: PickupCreated | PickupStatusChanged) -> None:
        self._events.append(event)
