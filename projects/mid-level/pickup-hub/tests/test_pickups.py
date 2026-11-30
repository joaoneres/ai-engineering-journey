"""Strategy, factory, service, and SQLite tests. No network and no shared database file."""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime
from enum import Enum
from pathlib import Path

from domain.pickup import Pickup
from domain.values import PickupScope, PickupStatus, StrategyName
from domain.pickup_dto import PickupDTO
from services.pickup_service import PickupService
from storage.sqlite_pickup_repository import SqlitePickupRepository
from factory.pickup_factory import PickupFactory
from strategies.city_strategy import CityStrategy
from strategies.country_strategy import CountryStrategy
from strategies.urgency_strategy import UrgencyStrategy


def sample_dto(**overrides) -> PickupDTO:
    """A valid DTO. Tests override one field at a time."""
    data = {
        "origin": "Campinas",
        "destination": "Santos",
        "cargo_type": "boxes",
        "urgency": "low",
        "city": "Santos",
    }
    data.update(overrides)
    return PickupDTO(**data)


class RecordingObserver:
    """Stores events so tests can see created and updated."""

    def __init__(self) -> None:
        self.events: list[tuple[str, int | None]] = []

    def on_event(self, event: str, pickup: Pickup) -> None:
        self.events.append((event, pickup.id))


class FakeRepository:
    """In-memory repository. It does not open SQLite."""

    def __init__(self) -> None:
        self.pickups: list[Pickup] = []
        self._next_id = 1

    def add(self, pickup: Pickup) -> Pickup:
        pickup.assign_id(self._next_id)
        self._next_id += 1
        self.pickups.append(pickup)
        return pickup

    def save(self, pickup: Pickup) -> None:
        if self.get(pickup.id) is None:
            raise LookupError(f"Pickup {pickup.id} was not found.")

    def list_all(self) -> list[Pickup]:
        return list(self.pickups)

    def filter_by(self, field: str, value: str) -> list[Pickup]:
        return [
            pickup
            for pickup in self.pickups
            if _stored(getattr(pickup, field)) == value
        ]

    def get(self, pickup_id: int) -> Pickup | None:
        for pickup in self.pickups:
            if pickup.id == pickup_id:
                return pickup
        return None

    def delete(self, pickup_id: int) -> bool:
        pickup = self.get(pickup_id)
        if pickup is None:
            return False
        self.pickups.remove(pickup)
        return True

    def count_by_status(self) -> dict[PickupStatus, int]:
        counts: dict[str, int] = {}
        for pickup in self.pickups:
            counts[pickup.status] = counts.get(pickup.status, 0) + 1
        return counts


def _stored(value: object) -> object:
    """Compare enum fields by the label stored in the database."""
    return value.value if isinstance(value, Enum) else value


class StrategyTests(unittest.TestCase):
    def test_urgency_maps_high_medium_and_low(self) -> None:
        strategy = UrgencyStrategy()
        self.assertEqual(strategy.prioritize(sample_dto(urgency="high")), 3)
        self.assertEqual(strategy.prioritize(sample_dto(urgency="medium")), 2)
        self.assertEqual(strategy.prioritize(sample_dto(urgency="low")), 1)

    def test_city_raises_sao_paulo_only(self) -> None:
        strategy = CityStrategy()
        self.assertEqual(strategy.prioritize(sample_dto(city="Sao Paulo")), 3)
        self.assertEqual(strategy.prioritize(sample_dto(city="santos")), 1)


class FactoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.factory = PickupFactory(
            {StrategyName.URGENCY: UrgencyStrategy(), StrategyName.CITY: CityStrategy()}
        ).for_scope(PickupScope.NATIONAL)

    def test_same_dto_changes_priority_when_the_strategy_changes(self) -> None:
        dto = sample_dto(urgency="low", city="Sao Paulo")
        by_urgency = self.factory.create(dto, StrategyName.URGENCY)
        by_city = self.factory.create(dto, StrategyName.CITY)
        self.assertEqual(by_urgency.priority, 1)
        self.assertEqual(by_city.priority, 3)
        self.assertEqual(by_urgency.status, PickupStatus.PENDING)
        self.assertIsInstance(by_urgency.created_at, datetime)
        self.assertIsNone(by_urgency.id)

    def test_missing_origin_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.factory.create(sample_dto(origin="  "))


class ServiceTests(unittest.TestCase):
    def test_create_notifies_created_and_update_notifies_updated(self) -> None:
        observer = RecordingObserver()
        repository = FakeRepository()
        factory = PickupFactory(
            {StrategyName.URGENCY: UrgencyStrategy(), StrategyName.CITY: CityStrategy()}
        )
        service = PickupService(repository, factory, [observer])

        pickup = service.create(sample_dto(urgency="high", city="Santos"), StrategyName.URGENCY)
        self.assertEqual(pickup.priority, 3)
        self.assertEqual(observer.events, [("created", pickup.id)])

        service.update_status(pickup.id, PickupStatus.IN_TRANSIT)
        self.assertEqual(observer.events[1], ("updated", pickup.id))

    def test_summary_counts_statuses(self) -> None:
        factory = PickupFactory({StrategyName.URGENCY: UrgencyStrategy()})
        service = PickupService(FakeRepository(), factory, [])
        service.create(sample_dto(), StrategyName.URGENCY)
        summary = service.summary()
        self.assertEqual(summary.total, 1)
        self.assertEqual(summary.by_status[PickupStatus.PENDING], 1)
        self.assertEqual(summary.by_status[PickupStatus.COLLECTED], 0)

    def test_delete_removes_the_pickup(self) -> None:
        factory = PickupFactory({StrategyName.URGENCY: UrgencyStrategy()})
        service = PickupService(FakeRepository(), factory, [])
        pickup = service.create(sample_dto(), StrategyName.URGENCY)
        service.delete(pickup.id)
        self.assertEqual(service.list_all(), [])

    def test_unknown_id_raises_lookup_error(self) -> None:
        factory = PickupFactory({StrategyName.URGENCY: UrgencyStrategy()})
        service = PickupService(FakeRepository(), factory, [])
        with self.assertRaises(LookupError):
            service.update_status(99, PickupStatus.COLLECTED)

    def test_status_skips_are_rejected_by_the_aggregate(self) -> None:
        factory = PickupFactory({StrategyName.URGENCY: UrgencyStrategy()})
        service = PickupService(FakeRepository(), factory, [])
        pickup = service.create(sample_dto(), StrategyName.URGENCY)
        with self.assertRaises(ValueError):
            service.update_status(pickup.id, PickupStatus.COLLECTED)


class InternationalFactoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.factory = PickupFactory(
            {
                StrategyName.URGENCY: UrgencyStrategy(),
                StrategyName.CITY: CityStrategy(),
                StrategyName.COUNTRY: CountryStrategy(),
            }
        )

    def test_high_urgency_overrides_the_country_strategy(self) -> None:
        dto = sample_dto(urgency="high", country="France", scope=PickupScope.INTERNATIONAL)
        pickup = self.factory.for_scope(PickupScope.INTERNATIONAL).create(dto, StrategyName.COUNTRY)
        self.assertEqual(pickup.priority, 3)
        self.assertEqual(pickup.scope, PickupScope.INTERNATIONAL)
        self.assertEqual(pickup.country, "France")

    def test_country_strategy_ranks_the_united_states(self) -> None:
        usa = sample_dto(urgency="low", country="United States", scope=PickupScope.INTERNATIONAL)
        france = sample_dto(urgency="low", country="France", scope=PickupScope.INTERNATIONAL)
        abroad = self.factory.for_scope(PickupScope.INTERNATIONAL)
        self.assertEqual(abroad.create(usa, StrategyName.COUNTRY).priority, 3)
        self.assertEqual(abroad.create(france, StrategyName.COUNTRY).priority, 1)

    def test_country_is_required(self) -> None:
        dto = sample_dto(country="  ", scope=PickupScope.INTERNATIONAL)
        with self.assertRaises(ValueError):
            self.factory.for_scope(PickupScope.INTERNATIONAL).create(dto, StrategyName.COUNTRY)

    def test_service_uses_the_factory_for_the_dto_scope(self) -> None:
        service = PickupService(FakeRepository(), self.factory, [])
        national = service.create(
            sample_dto(urgency="low", city="Sao Paulo"),
            StrategyName.CITY,
        )
        international = service.create(
            sample_dto(urgency="low", country="France", scope=PickupScope.INTERNATIONAL),
            StrategyName.COUNTRY,
        )
        self.assertEqual(national.priority, 3)
        self.assertEqual(national.scope, PickupScope.NATIONAL)
        self.assertEqual(international.priority, 1)
        self.assertEqual(international.country, "France")
        self.assertEqual(
            service.strategy_names(PickupScope.NATIONAL),
            (StrategyName.URGENCY, StrategyName.CITY),
        )
        self.assertEqual(
            service.strategy_names(PickupScope.INTERNATIONAL),
            (StrategyName.URGENCY, StrategyName.COUNTRY),
        )


class SqliteRepositoryTests(unittest.TestCase):
    def test_round_trip_uses_a_temporary_database(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "pickups.db")
            observer = RecordingObserver()
            repository = SqlitePickupRepository(path)
            factory = PickupFactory(
                {
                    StrategyName.URGENCY: UrgencyStrategy(),
                    StrategyName.CITY: CityStrategy(),
                    StrategyName.COUNTRY: CountryStrategy(),
                }
            )
            service = PickupService(repository, factory, [observer])

            pickup = service.create(sample_dto(city="Sao Paulo"), StrategyName.CITY)
            self.assertEqual(pickup.priority, 3)
            self.assertEqual(observer.events[0][0], "created")

            listed = service.list_all()
            self.assertEqual(len(listed), 1)
            self.assertEqual(listed[0].city, "Sao Paulo")

            matched = service.filter_by("city", "Sao Paulo")
            self.assertEqual(matched[0].id, pickup.id)

            service.update_status(pickup.id, PickupStatus.IN_TRANSIT)
            self.assertEqual(observer.events[-1][0], "updated")
            service.update_status(pickup.id, PickupStatus.COLLECTED)
            self.assertEqual(service.summary().by_status[PickupStatus.COLLECTED], 1)

            abroad = service.create(
                sample_dto(urgency="low", country="France", scope=PickupScope.INTERNATIONAL),
                StrategyName.COUNTRY,
            )
            stored = service.list_all()
            self.assertEqual(stored[-1].country, "France")
            self.assertEqual(stored[-1].scope, PickupScope.INTERNATIONAL)
            self.assertEqual(stored[-1].id, abroad.id)

            service.delete(pickup.id)
            service.delete(abroad.id)
            self.assertEqual(service.list_all(), [])


if __name__ == "__main__":
    unittest.main()
