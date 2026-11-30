"""Factory for pickups inside one country. The caller picks the strategy."""

from __future__ import annotations

from domain.contracts import PrioritizationStrategy
from domain.pickup import Pickup
from domain.pickup_dto import PickupDTO
from domain.values import StrategyName
from factory.assembly import lookup_strategy, open_pickup, validate_dto


class NationalPickupFactory:
    """Uses urgency and city. The strategy name from the caller is the one applied."""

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
        """Validate the DTO and prioritize with the strategy the caller named."""
        validate_dto(dto, require_country=False)
        strategy = lookup_strategy(self._strategies, strategy_name)
        return open_pickup(dto, strategy.prioritize(dto))
