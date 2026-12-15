"""Turns PydanticAI / provider errors into the domain's ModelCallError.

Temporary (retried): timeout, connection, rate limit, overload, 5xx.
Permanent: invalid output after the corrections, rejected request,
authentication, no balance left.
"""

from pydantic_ai.exceptions import (
    ModelAPIError,
    ModelConnectionError,
    ModelHTTPError,
    ModelQuotaExceededError,
    ModelRateLimitError,
    ModelRequestRejectedError,
    ModelServerError,
    ModelTimeoutError,
    ModelUnavailableError,
    UnexpectedModelBehavior,
)

from domain.errors import ModelCallError
from domain.ports import ModelCallRecord
from infrastructure.redis.limits import LimitExceeded


def to_model_call_error(exc: BaseException, record: ModelCallRecord) -> ModelCallError | None:
    """Returns None for errors that are not about the model call."""
    name = type(exc).__name__
    if isinstance(exc, LimitExceeded):
        return ModelCallError("rate_limited", temporary=True, detail=exc.name, record=record)
    if isinstance(exc, TimeoutError | ModelTimeoutError):
        return ModelCallError("model_timeout", temporary=True, detail=name, record=record)
    if isinstance(exc, ModelQuotaExceededError):
        return ModelCallError("model_quota_exceeded", temporary=False, detail=name, record=record)
    if isinstance(exc, ModelRateLimitError):
        return ModelCallError("model_rate_limited", temporary=True, detail=name, record=record)
    if isinstance(exc, ModelUnavailableError | ModelServerError | ModelConnectionError):
        return ModelCallError("model_unavailable", temporary=True, detail=name, record=record)
    if isinstance(exc, ModelRequestRejectedError):
        return ModelCallError("model_rejected", temporary=False, detail=name, record=record)
    if isinstance(exc, ModelHTTPError):
        temporary = exc.status_code >= 500 or exc.status_code in (408, 429)
        return ModelCallError(
            "model_unavailable" if temporary else "model_rejected",
            temporary=temporary,
            detail=f"http {exc.status_code}",
            record=record,
        )
    if isinstance(exc, ModelAPIError):
        return ModelCallError("model_unavailable", temporary=True, detail=name, record=record)
    if isinstance(exc, UnexpectedModelBehavior):
        return ModelCallError("invalid_model_output", temporary=False, detail=name, record=record)
    return None
