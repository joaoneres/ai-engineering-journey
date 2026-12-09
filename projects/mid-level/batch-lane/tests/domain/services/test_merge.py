"""Tests which stored dates drop out of the consolidated layer."""

from domain.services.merge import stale_dates


def test_a_date_without_live_facts_is_stale():
    assert stale_dates(["2026-11-01", "2026-12-01"], ["2026-12-01"]) == ["2026-11-01"]


def test_live_dates_are_not_stale():
    assert stale_dates(["2026-12-01"], ["2026-12-01"]) == []
