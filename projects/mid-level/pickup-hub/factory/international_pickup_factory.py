"""Factory for pickups that cross a border. High urgency overrides the caller's choice."""

from __future__ import annotations

from domain.contracts import PrioritizationStrategy
from domain.pickup import Pickup
from domain.pickup_dto import PickupDTO
from domain.values import StrategyName, Urgency
from factory.assembly import lookup_strategy, open_pickup, validate_dto


class InternationalPickupFactory:
    """Uses urgency and country. A high urgency flag always selects urgency."""

    def __init__(self, strategies: dict[StrategyName, PrioritizationStrategy]) -> None:
        self._strategies = dict(strategies)

    def strategy_names(self) -> tuple[StrategyName, ...]:
        """Names the caller can pass to create."""
        return tuple(self._strategies)

    def create(
        self,
        dto: PickupDTO,
        strategy_name: StrategyName = StrategyName.URGENCY,
    ) -> Pickup:
        """Require a country, then apply this factory's selection rule."""
        validate_dto(dto, require_country=True)
        chosen = StrategyName.URGENCY if Urgency.parse(dto.urgency) is Urgency.HIGH else strategy_name
        strategy = lookup_strategy(self._strategies, chosen)
        return open_pickup(dto, strategy.prioritize(dto))
