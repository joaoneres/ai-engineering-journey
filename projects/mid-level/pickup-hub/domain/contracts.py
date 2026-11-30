"""Contracts for the pickup domain. Concrete classes stay outside this module."""

from __future__ import annotations

from typing import Protocol

from domain.pickup_dto import PickupDTO
from domain.values import PickupStatus, StrategyName

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from domain.pickup import Pickup


class PrioritizationStrategy(Protocol):
    """Calculates a numeric priority from a DTO."""

    def prioritize(self, dto: PickupDTO) -> int:
        """Return a priority number for this DTO."""


class PickupObserver(Protocol):
    """Reacts to pickup events without being known by name inside the model."""

    def on_event(self, event: str, pickup: Pickup) -> None:
        """Handle created or updated."""


class PickupFactoryContract(Protocol):
    """Builds a valid pickup from a DTO and a strategy name."""

    def strategy_names(self) -> tuple[StrategyName, ...]:
        """Names accepted by create."""

    def create(self, dto: PickupDTO, strategy_name: StrategyName = StrategyName.URGENCY) -> Pickup:
        """Return a pickup with priority, initial status, and creation time."""


class PickupRepository(Protocol):
    """The only port through which pickup state leaves the domain."""

    def add(self, pickup: Pickup) -> Pickup:
        """Insert a pickup, assign its id, and return it. Does not change status."""

    def save(self, pickup: Pickup) -> None:
        """Persist the aggregate as it is. Does not decide a new status."""

    def list_all(self) -> list[Pickup]:
        """Return every pickup, oldest id first."""

    def filter_by(self, field: str, value: str) -> list[Pickup]:
        """Return pickups whose field matches value."""

    def get(self, pickup_id: int) -> Pickup | None:
        """Return one pickup, or None."""

    def delete(self, pickup_id: int) -> bool:
        """Remove a pickup. False when the id does not exist."""

    def count_by_status(self) -> dict[PickupStatus, int]:
        """Return how many pickups are in each status."""
