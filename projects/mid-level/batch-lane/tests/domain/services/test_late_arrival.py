"""Tests the late-arrival rule against a closed operation date."""

from domain.services.late_arrival import is_late_arrival


def test_collection_for_a_closed_date_is_late():
    assert is_late_arrival("collections", "2026-12-01", {"2026-12-01"}) is True


def test_open_date_is_not_late():
    assert is_late_arrival("collections", "2026-12-02", {"2026-12-01"}) is False


def test_clients_are_never_late():
    assert is_late_arrival("clients", "2026-12-01", {"2026-12-01"}) is False
