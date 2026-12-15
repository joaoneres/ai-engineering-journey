"""HTTP POST of the result to the configured destination.

Headers sent with every delivery:
- X-Cloud-Triage-Delivery-Id: the receiver drops repeats by this id.
- X-Cloud-Triage-Attempt: attempt number.
- X-Cloud-Triage-Timestamp: Unix seconds when the body was signed.
- X-Cloud-Triage-Signature: sha256=<HMAC-SHA256 of "<timestamp>.<body>">.
"""

import hashlib
import hmac
import json
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any
from uuid import UUID

import httpx

from domain.ports import SendResult
from domain.webhook import REQUEST_TIMEOUT_SECONDS


def sign(secret: str, timestamp: str, body: bytes) -> str:
    digest = hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def parse_retry_after(value: str | None) -> float | None:
    if not value:
        return None
    value = value.strip()
    if value.isdigit():
        return float(value)
    try:
        when = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return max(0.0, (when - datetime.now(UTC)).total_seconds())


class HttpWebhookSender:
    def __init__(self, secret: str, client: httpx.AsyncClient | None = None) -> None:
        self._secret = secret
        self._client = client or httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS, follow_redirects=False)

    async def send(self, url: str, *, delivery_id: UUID, attempt: int, payload: dict[str, Any]) -> SendResult:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        timestamp = str(int(time.time()))
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "cloud-triage-webhook/1",
            "X-Cloud-Triage-Delivery-Id": str(delivery_id),
            "X-Cloud-Triage-Attempt": str(attempt),
            "X-Cloud-Triage-Timestamp": timestamp,
            "X-Cloud-Triage-Signature": sign(self._secret, timestamp, body),
        }
        started = time.perf_counter()
        try:
            response = await self._client.post(url, content=body, headers=headers, timeout=REQUEST_TIMEOUT_SECONDS)
        except httpx.TimeoutException:
            return SendResult(None, "timeout", self._elapsed(started))
        except httpx.HTTPError as exc:
            return SendResult(None, f"connection: {type(exc).__name__}", self._elapsed(started))
        return SendResult(
            response.status_code,
            None,
            self._elapsed(started),
            parse_retry_after(response.headers.get("Retry-After")),
        )

    @staticmethod
    def _elapsed(started: float) -> int:
        return int((time.perf_counter() - started) * 1000)

    async def close(self) -> None:
        await self._client.aclose()
