"""Access key check and per-client rate limit, as FastAPI dependencies.

The key travels in X-API-Key. Missing and wrong keys get the same generic
401. The key is compared in constant time and never logged.
"""

import hmac
import logging

from fastapi import Depends, Header, HTTPException, Request

from application.logs import log_event
from infrastructure.redis.limits import LimitExceeded

UNAUTHORIZED = "Não autorizado"


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def require_api_key(request: Request, x_api_key: str | None = Header(default=None)) -> None:
    container = request.app.state.container
    received = (x_api_key or "").encode()
    # Compare against every accepted key, without stopping early.
    matches = [hmac.compare_digest(received, key.encode()) for key in container.settings.accepted_api_keys]
    if x_api_key and any(matches):
        return
    route = request.scope.get("route")
    log_event(
        "auth_rejected",
        level=logging.WARNING,
        environment=container.settings.environment,
        endpoint=f"{request.method} {getattr(route, 'path', request.url.path)}",
        request_id=request.state.request_id,
    )
    raise HTTPException(status_code=401, detail=UNAUTHORIZED)


async def rate_limit(request: Request) -> None:
    container = request.app.state.container
    try:
        await container.limits.per_minute(
            "api", container.settings.api_rate_limit_per_minute, client=_client_ip(request)
        )
    except LimitExceeded as exc:
        raise HTTPException(
            status_code=429,
            detail="Muitas requisições em pouco tempo",
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc
    except Exception as exc:  # Redis down: the limit is skipped, not the request
        log_event("rate_limit_unavailable", level=logging.WARNING, error=type(exc).__name__)


protected = [Depends(require_api_key), Depends(rate_limit)]
