"""Tests that incremental ingest keeps only unseen business codes."""

from domain.services.source_delta import changed_records
from domain.services.source_delta import last_business_code
from domain.services.source_delta import unseen_records


def test_unseen_records_skip_codes_already_known():
    records = [
        {"client_code": "CL-1", "name": "Old"},
        {"client_code": "CL-2", "name": "New"},
        {"client_code": "CL-2", "name": "Again"},
    ]
    selected = unseen_records(records, "clients", {"CL-1"})
    assert [row["client_code"] for row in selected] == ["CL-2"]


def test_last_business_code_is_the_final_new_code():
    records = [
        {"client_code": "CL-1"},
        {"client_code": "CL-2"},
    ]
    assert last_business_code(records, "clients") == "CL-2"


def test_changed_records_keep_an_updated_payload():
    records = [
        {"client_code": "CL-1", "name": "Old"},
        {"client_code": "CL-2", "name": "Same"},
    ]
    known = {
        "CL-1": '{"client_code": "CL-1", "name": "Old"}',
        "CL-2": '{"client_code": "CL-2", "name": "Same"}',
    }
    records[0]["name"] = "New"
    selected = changed_records(records, "clients", known)
    assert [row["client_code"] for row in selected] == ["CL-1"]
