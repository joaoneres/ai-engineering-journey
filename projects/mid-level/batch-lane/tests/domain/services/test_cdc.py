"""Tests insert, update, and delete resolution for a simulated change."""

from domain.enums import Change
from domain.services.cdc import resolve_change


def test_a_new_code_without_change_is_insert():
    assert resolve_change({"collection_code": "COL-1"}, False) is Change.INSERT


def test_an_existing_code_without_change_is_update():
    assert resolve_change({"collection_code": "COL-1"}, True) is Change.UPDATE


def test_an_explicit_delete_is_delete():
    assert resolve_change({"collection_code": "COL-1", "change": "delete"}, True) is Change.DELETE
