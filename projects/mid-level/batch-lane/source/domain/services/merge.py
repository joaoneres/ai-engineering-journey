"""Dates in the final layer that no longer have a live operational fact."""


def stale_dates(stored, live):
    """Return stored dates that are missing from the current live set."""
    return sorted(set(stored) - set(live))
