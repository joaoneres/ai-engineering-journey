"""Prints an email-style notice. No real messaging."""

from domain.pickup import Pickup


class EmailObserver:
    """Receives PickupCreated and PickupStatusChanged after the service publishes them."""

    def on_event(self, event: str, pickup: Pickup) -> None:
        """Record the event as an email notice."""
        print(
            f"[email] {event}: pickup {pickup.id} "
            f"({pickup.origin} -> {pickup.destination}) is {pickup.status.value}"
        )
