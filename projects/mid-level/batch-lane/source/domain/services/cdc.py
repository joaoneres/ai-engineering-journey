"""Resolve a simulated CDC operation. A missing change is insert or update."""

from domain.enums import Change
from domain.enums.parse_enum import parse_enum


def resolve_change(payload, exists):
    """Return the change for this payload. Blank change follows whether the code exists."""
    if not isinstance(payload, dict):
        payload = {}
    raw = payload.get("change")
    if raw is None or raw == "":
        if exists:
            return Change.UPDATE
        return Change.INSERT
    return parse_enum(Change, raw)
