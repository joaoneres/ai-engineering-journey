"""Structured log events. The formatter in infrastructure turns them into JSON.

Never pass the message text, keys or secrets here: only ids, codes and numbers.
"""

import logging
from decimal import Decimal
from enum import Enum
from typing import Any
from uuid import UUID

logger = logging.getLogger("cloud_triage")


def _plain(value: Any) -> Any:
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Decimal):
        return float(value)
    return value


def log_event(event: str, *, level: int = logging.INFO, **fields: Any) -> None:
    clean = {key: _plain(value) for key, value in fields.items()}
    logger.log(level, event, extra={"event": event, "fields": clean})
