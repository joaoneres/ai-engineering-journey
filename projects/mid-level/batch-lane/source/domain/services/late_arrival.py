"""A row is late when its operation date was already closed in daily_operations."""

PERIOD_TABLES = ("collections", "deliveries", "occurrences")


def is_late_arrival(target_table, operation_date, closed):
    """True when this fact belongs to a date that already has a consolidated load."""
    if target_table not in PERIOD_TABLES:
        return False
    if not operation_date:
        return False
    return operation_date in closed
