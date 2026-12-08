"""Tests the catalog: required fields and the parent hierarchy."""

from domain.services.catalog import Parent
from domain.services.catalog import SPEC


def test_required_fields_match_the_destination():
    """Check which fields the destination requires."""
    clients = {field.name: field.required for field in SPEC["clients"]["fields"]}
    assert clients["name"]
    assert clients["region"]
    collections = {field.name: field.required for field in SPEC["collections"]["fields"]}
    assert collections["operation_date"]
    assert not collections["actual_deadline"]


def test_parent_links_follow_the_hierarchy():
    """Check the parent of a collection, a delivery, and an occurrence."""
    assert SPEC["clients"]["parents"] == ()
    assert SPEC["units"]["parents"] == ()
    assert SPEC["collections"]["parents"] == (
        Parent("client_code", "clients", "client_id", True),
    )
    delivery_tables = [parent.parent_table for parent in SPEC["deliveries"]["parents"]]
    assert delivery_tables == ["collections", "clients", "units"]
    occurrence = {parent.payload: parent.required for parent in SPEC["occurrences"]["parents"]}
    assert occurrence["collection_code"]
    assert not occurrence["delivery_id"]
