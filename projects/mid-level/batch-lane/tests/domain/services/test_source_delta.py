"""Tests that incremental ingest keeps only unseen business codes."""

from domain.services.source_delta import unseen_records


def test_unseen_records_skip_codes_already_known():
    records = [
        {"client_code": "CL-1", "name": "Old"},
        {"client_code": "CL-2", "name": "New"},
        {"client_code": "CL-2", "name": "Again"},
    ]
    selected = unseen_records(records, "clients", {"CL-1"})
    assert [row["client_code"] for row in selected] == ["CL-2"]
