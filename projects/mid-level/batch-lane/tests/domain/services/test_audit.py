"""Tests the field diff stored as a minimum change history."""

from domain.services.audit import field_changes


def test_field_changes_keep_only_the_values_that_moved():
    before = {"owner": "Marina Costa", "status": "pending", "deleted": 0}
    after = {"owner": "Other Desk", "status": "pending", "deleted": 0}
    found = field_changes("collections", before, after)
    assert found == [
        {
            "field": "owner",
            "before_value": "Marina Costa",
            "after_value": "Other Desk",
        }
    ]


def test_field_changes_include_a_logical_delete():
    before = {"owner": "Marina Costa", "deleted": 0}
    after = {"owner": "Marina Costa", "deleted": 1}
    found = field_changes("collections", before, after)
    assert {"field": "deleted", "before_value": "0", "after_value": "1"} in found
