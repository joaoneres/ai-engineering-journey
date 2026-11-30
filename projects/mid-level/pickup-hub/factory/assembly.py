"""Shared checks and opening used by both pickup factories."""

from __future__ import annotations

from datetime import datetime

from domain.contracts import PrioritizationStrategy
from domain.pickup import Pickup
from domain.pickup_dto import PickupDTO
from domain.values import StrategyName, Urgency

_REQUIRED_TEXT = ("origin", "destination", "cargo_type", "city")
_MAX_LENGTH = {
    "origin": 200,
    "destination": 200,
    "cargo_type": 100,
    "city": 100,
    "country": 100,
}


def validate_dto(dto: PickupDTO, *, require_country: bool) -> None:
    """Reject a DTO that cannot become a pickup."""
    required = _REQUIRED_TEXT + (("country",) if require_country else ())
    for field_name in required:
        value = getattr(dto, field_name)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field_name} is required.")
        if len(value.strip()) > _MAX_LENGTH[field_name]:
            limit = _MAX_LENGTH[field_name]
            raise ValueError(f"{field_name} must be at most {limit} characters.")
    Urgency.parse(dto.urgency)


def lookup_strategy(
    strategies: dict[StrategyName, PrioritizationStrategy],
    strategy_name: StrategyName,
) -> PrioritizationStrategy:
    """Return the strategy registered under that name."""
    try:
        return strategies[strategy_name]
    except KeyError as error:
        known = ", ".join(name.value for name in strategies)
        raise ValueError(f"Unknown strategy '{strategy_name.value}'. Use: {known}.") from error


def open_pickup(dto: PickupDTO, priority: int) -> Pickup:
    """Open a pending pickup from an already validated DTO."""
    return Pickup.open(
        origin=dto.origin.strip(),
        destination=dto.destination.strip(),
        cargo_type=dto.cargo_type.strip(),
        urgency=Urgency.parse(dto.urgency),
        city=dto.city.strip(),
        country=dto.country.strip(),
        scope=dto.scope,
        priority=priority,
        created_at=datetime.now().replace(microsecond=0),
    )
