"""Domain events emitted by the Pickup aggregate."""

from __future__ import annotations

from typing import TYPE_CHECKING

from domain.values import PickupStatus

if TYPE_CHECKING:
    from domain.pickup import Pickup


class PickupCreated:
    """Recorded when a new pickup is opened. The name stays created for notifiers."""

    name = "created"

    def __init__(self, pickup: Pickup) -> None:
        self.pickup = pickup


class PickupStatusChanged:
    """Recorded when the aggregate accepts a status transition."""

    name = "updated"

    def __init__(self, pickup: Pickup, old_status: PickupStatus, new_status: PickupStatus) -> None:
        self.pickup = pickup
        self.old_status = old_status
        self.new_status = new_status
