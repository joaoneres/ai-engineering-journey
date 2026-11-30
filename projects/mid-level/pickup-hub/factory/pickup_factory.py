"""Factory Method. One class returns the concrete factory for a scope."""

from __future__ import annotations

from domain.contracts import PickupFactoryContract, PrioritizationStrategy
from domain.values import PickupScope, StrategyName
from factory.international_pickup_factory import InternationalPickupFactory
from factory.national_pickup_factory import NationalPickupFactory

_IMPLEMENTATIONS: dict[PickupScope, type[PickupFactoryContract]] = {
    PickupScope.NATIONAL: NationalPickupFactory,
    PickupScope.INTERNATIONAL: InternationalPickupFactory,
}
_STRATEGY_NAMES = {
    PickupScope.NATIONAL: (StrategyName.URGENCY, StrategyName.CITY),
    PickupScope.INTERNATIONAL: (StrategyName.URGENCY, StrategyName.COUNTRY),
}


class PickupFactory:
    """Holds the strategies and returns a national or international factory."""

    def __init__(self, strategies: dict[StrategyName, PrioritizationStrategy]) -> None:
        self._strategies = dict(strategies)

    def for_scope(self, scope: PickupScope) -> PickupFactoryContract:
        """Return the concrete factory for this scope, sharing the stored strategies."""
        try:
            implementation = _IMPLEMENTATIONS[scope]
            names = _STRATEGY_NAMES[scope]
        except KeyError as error:
            known = ", ".join(item.value for item in _IMPLEMENTATIONS)
            raise ValueError(f"Unknown scope '{scope.value}'. Use: {known}.") from error
        selected = {name: self._strategies[name] for name in names if name in self._strategies}
        if not selected:
            required = ", ".join(name.value for name in names)
            raise ValueError(f"No strategies registered for {scope.value}. Need: {required}.")
        return implementation(selected)
