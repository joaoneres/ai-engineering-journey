"""DTO carried from the edge into the factory and the strategies."""

from __future__ import annotations

from dataclasses import dataclass

from domain.values import PickupScope, PickupStatus


@dataclass(frozen=True)
class PickupDTO:
    """Pickup data with no transport details (no headers, no query params)."""

    origin: str
    destination: str
    cargo_type: str
    urgency: str
    city: str
    country: str = ""
    scope: PickupScope = PickupScope.NATIONAL
    status: PickupStatus = PickupStatus.PENDING
    id: int | None = None
