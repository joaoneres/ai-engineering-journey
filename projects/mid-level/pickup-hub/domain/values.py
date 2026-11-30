"""Closed sets of pickup values."""

from __future__ import annotations

from enum import Enum


class StrategyName(Enum):
    """Names of the prioritization strategies the factory can apply."""

    URGENCY = "urgency"
    CITY = "city"
    COUNTRY = "country"


class PickupScope(Enum):
    """Which factory builds the pickup."""

    NATIONAL = "national"
    INTERNATIONAL = "international"

    @classmethod
    def parse(cls, raw: str) -> PickupScope:
        """Accept a terminal or stored label and return the matching member."""
        text = raw.strip().lower()
        try:
            return cls(text)
        except ValueError:
            allowed = ", ".join(item.value for item in cls)
            raise ValueError(f"Invalid scope. Use: {allowed}.") from None


class Urgency(Enum):
    """A pickup urgency flag: low, medium, or high."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

    @classmethod
    def parse(cls, raw: str) -> Urgency:
        """Accept a terminal or stored label and return the matching member."""
        text = raw.strip().lower()
        try:
            return cls(text)
        except ValueError:
            allowed = ", ".join(item.value for item in cls)
            raise ValueError(f"Invalid urgency. Use: {allowed}.") from None


class PickupStatus(Enum):
    """A pickup lifecycle status."""

    PENDING = "pending"
    IN_TRANSIT = "in_transit"
    COLLECTED = "collected"
    CANCELED = "canceled"

    @classmethod
    def parse(cls, raw: str) -> PickupStatus:
        """Accept a terminal or stored label and return the matching member."""
        text = raw.strip().lower()
        try:
            return cls(text)
        except ValueError:
            allowed = ", ".join(item.value for item in cls)
            raise ValueError(f"Invalid status. Use: {allowed}.") from None
