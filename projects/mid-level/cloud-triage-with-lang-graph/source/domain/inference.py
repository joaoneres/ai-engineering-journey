from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from domain.values import InferenceStatus, InferenceStep

MILLION = Decimal(1_000_000)


@dataclass(frozen=True)
class ModelPrice:
    """US$ per million tokens."""

    input: Decimal
    cached_input: Decimal
    output: Decimal
    # DeepSeek charges double in its peak hours (UTC, weekdays).
    peak_multiplier: Decimal = Decimal(1)
    peak_hours_utc: tuple[tuple[int, int], ...] = ()


# Prices checked on 2026-12-09 on the official pricing pages.
PRICES: dict[str, ModelPrice] = {
    "deepseek-flash": ModelPrice(
        input=Decimal("0.15"),
        cached_input=Decimal("0.003"),
        output=Decimal("0.60"),
        peak_multiplier=Decimal(2),
        peak_hours_utc=((1, 4), (6, 10)),
    ),
    "text-embedding-3-small": ModelPrice(
        input=Decimal("0.02"), cached_input=Decimal("0.02"), output=Decimal(0)
    ),
}


def is_peak(price: ModelPrice, at: datetime) -> bool:
    if at.weekday() >= 5:
        return False
    return any(start <= at.hour < end for start, end in price.peak_hours_utc)


def estimate_cost(
    model: str,
    *,
    input_tokens: int,
    cached_input_tokens: int,
    output_tokens: int,
    at: datetime,
) -> Decimal | None:
    """Estimated cost in US$. `input_tokens` includes the cached ones."""
    price = PRICES.get(model)
    if price is None:
        return None
    uncached = max(input_tokens - cached_input_tokens, 0)
    cost = (
        Decimal(uncached) * price.input
        + Decimal(cached_input_tokens) * price.cached_input
        + Decimal(output_tokens) * price.output
    ) / MILLION
    if is_peak(price, at):
        cost *= price.peak_multiplier
    return cost.quantize(Decimal("0.00000001"))


@dataclass
class Inference:
    request_id: UUID | None
    step: InferenceStep
    attempt: int
    model: str
    status: InferenceStatus
    created_at: datetime
    prompt_id: UUID | None = None
    input_messages: list[dict[str, Any]] = field(default_factory=list)
    response: dict[str, Any] | None = None
    output_validation_retries: int = 0
    input_tokens: int = 0
    cached_input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    estimated_cost: Decimal | None = None
    error: str | None = None
    id: UUID = field(default_factory=uuid4)

    def __post_init__(self) -> None:
        if self.estimated_cost is None:
            self.estimated_cost = estimate_cost(
                self.model,
                input_tokens=self.input_tokens,
                cached_input_tokens=self.cached_input_tokens,
                output_tokens=self.output_tokens,
                at=self.created_at,
            )
