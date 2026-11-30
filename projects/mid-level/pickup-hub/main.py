"""Composition root. This is the only module that knows the concrete classes."""

from __future__ import annotations

from pathlib import Path

from services.pickup_service import PickupService
from storage.sqlite_pickup_repository import SqlitePickupRepository
from ui.pickup_controller import PickupController
from factory.pickup_factory import PickupFactory
from observers.email_observer import EmailObserver
from observers.sms_observer import SmsObserver
from strategies.city_strategy import CityStrategy
from strategies.country_strategy import CountryStrategy
from strategies.urgency_strategy import UrgencyStrategy
from domain.values import StrategyName


def build_controller(database_path: str | None = None) -> PickupController:
    """Wire leaves first, then one factory, then the service and the controller."""
    urgency_strategy = UrgencyStrategy()
    city_strategy = CityStrategy()
    country_strategy = CountryStrategy()
    email_observer = EmailObserver()
    sms_observer = SmsObserver()

    factory = PickupFactory(
        {
            StrategyName.URGENCY: urgency_strategy,
            StrategyName.CITY: city_strategy,
            StrategyName.COUNTRY: country_strategy,
        }
    )
    observers = [email_observer, sms_observer]
    path = database_path or str(Path(__file__).resolve().parent / "pickups.db")
    repository = SqlitePickupRepository(path)
    service = PickupService(repository, factory, observers)
    return PickupController(service)


def main() -> None:
    """Start the terminal menu."""
    build_controller().run()


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")
