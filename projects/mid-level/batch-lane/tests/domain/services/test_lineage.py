"""Tests the destination path stored on a lineage row."""

from domain.services.lineage import CONSOLIDATED_STAGES
from domain.services.lineage import consolidated_destination
from domain.services.lineage import operational_destination
from domain.services.lineage import table_for_record_type


def test_operational_destination_is_the_table():
    assert operational_destination("collections") == "collections"


def test_consolidated_destination_names_the_date_outputs():
    assert consolidated_destination("collections", "2026-12-01") == (
        "collections;daily_operations/2026-12-01;processed/date=2026-12-01"
    )


def test_consolidated_stages_follow_load():
    assert CONSOLIDATED_STAGES.endswith(",consolidated")


def test_record_type_maps_to_the_table():
    assert table_for_record_type("collection") == "collections"
