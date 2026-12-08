"""Tests for an empty choice and the CLI grid columns."""

import pytest

from domain.exceptions import NotFound
from interfaces.cli.records import choose
from interfaces.cli.tables import grid


def test_choose_refuses_an_empty_list():
    """Choosing from an empty list raises NotFound."""
    with pytest.raises(NotFound):
        choose("Client", [], lambda row: "x")


def test_grid_keeps_the_requested_columns():
    """The grid keeps only the requested columns."""
    view = grid("Clients", [{"id": 1, "status": "valid"}], ("id", "status"))
    assert [column.header for column in view.columns] == ["id", "status"]
