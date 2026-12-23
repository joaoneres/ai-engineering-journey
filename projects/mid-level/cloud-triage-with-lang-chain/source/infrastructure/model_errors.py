"""Turns LangChain / provider errors into the domain's ModelCallError.

Temporary (retried by the worker): timeout, connection, rate limit, overload, 5xx.
Permanent: invalid output after the corrections, rejected request, authentication.
"""

from openai import APIConnectionError, APIStatusError, APITimeoutError

from domain.errors import ModelCallError
from domain.ports import ModelCallRecord
from infrastructure.redis.limits import LimitExceeded


class InvalidStructuredOutput(Exception):
    """The model output still failed schema validation after the allowed retries."""


def to_model_call_error(exc: BaseException, record: ModelCallRecord) -> ModelCallError | None:
    """Returns None for errors that are not about the model call."""
    name = type(exc).__name__
    if isinstance(exc, LimitExceeded):
        return ModelCallError("rate_limited", temporary=True, detail=exc.name, record=record)
    if isinstance(exc, InvalidStructuredOutput):
        return ModelCallError("invalid_model_output", temporary=False, detail=name, record=record)
    if isinstance(exc, TimeoutError | APITimeoutError):
        return ModelCallError("model_timeout", temporary=True, detail=name, record=record)
    if isinstance(exc, APIConnectionError):
        return ModelCallError("model_unavailable", temporary=True, detail=name, record=record)
    if isinstance(exc, APIStatusError):
        temporary = exc.status_code >= 500 or exc.status_code in (408, 429)
        if exc.status_code == 429:
            code = "model_rate_limited"
        elif temporary:
            code = "model_unavailable"
        else:
            code = "model_rejected"
        return ModelCallError(code, temporary=temporary, detail=f"http {exc.status_code}", record=record)
    return None
