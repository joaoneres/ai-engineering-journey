"""Tests the UTC clock: the instant, the ISO format, and the duration in milliseconds."""

from datetime import datetime, timedelta, timezone

from domain.services.clock import duration_ms
from domain.services.clock import format_utc
from domain.services.clock import utc_now


def test_utc_now_is_an_aware_utc_instant():
    """Check that the current instant carries the UTC offset."""
    moment = utc_now()
    assert moment.tzinfo is not None
    assert moment.utcoffset() == timedelta(0)


def test_format_utc_writes_an_iso_instant():
    """Check the ISO-8601 text and the Z suffix."""
    moment = datetime(2026, 12, 7, 15, 0, 1, 250000, tzinfo=timezone.utc)
    assert format_utc(moment) == "2026-12-07T15:00:01.250000Z"


def test_duration_ms_is_the_elapsed_milliseconds():
    """Check the duration between two instants, in milliseconds."""
    start = datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)
    finish = start + timedelta(seconds=2)
    assert duration_ms(format_utc(start), format_utc(finish)) == 2000
