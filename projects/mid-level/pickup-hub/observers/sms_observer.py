"""Prints an SMS-style notice. No real messaging."""

from domain.pickup import Pickup


class SmsObserver:
    """Receives PickupCreated and PickupStatusChanged after the service publishes them."""

    def on_event(self, event: str, pickup: Pickup) -> None:
        """Record the event as an SMS notice."""
        print(f"[sms] {event}: pickup {pickup.id} in {pickup.city} is {pickup.status.value}")
