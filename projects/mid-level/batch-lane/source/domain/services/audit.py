"""Build a minimum field history for one CDC change."""

from domain.services.catalog import SPEC


def field_changes(table, before, after):
    """Return each catalog field, plus deleted, whose stored text changed."""
    before = before or {}
    after = after or {}
    names = [field.name for field in SPEC[table]["fields"]]
    names.append("deleted")
    rows = []
    for name in names:
        left = _text(before.get(name))
        right = _text(after.get(name))
        if left == right:
            continue
        rows.append({"field": name, "before_value": left, "after_value": right})
    return rows


def _text(value):
    if value is None:
        return ""
    return str(value)
