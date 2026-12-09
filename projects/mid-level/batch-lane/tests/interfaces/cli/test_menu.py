"""The interactive menu loads without Redis or RQ."""

from interfaces.cli.menu import _MENU


def test_the_menu_lists_drivers_tickets_and_routes():
    labels = [item[0] for item in _MENU if isinstance(item, tuple)]
    assert "List drivers" in labels
    assert "List tickets" in labels
    assert "List routes" in labels
    assert "Enqueue one pass" in labels
