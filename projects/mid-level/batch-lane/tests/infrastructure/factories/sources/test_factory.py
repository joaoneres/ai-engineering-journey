"""Tests that the factory returns the four origin connectors."""

import pytest

from domain.enums import SourceName
from domain.exceptions import FileRefusal
from infrastructure.factories import source_connector


def test_unknown_origin_is_refused():
    with pytest.raises(FileRefusal):
        source_connector("tickets")


def test_collections_api_reads_json():
    records = source_connector(SourceName.COLLECTIONS_API.value).read()
    assert len(records) == 10
    assert records[0]["collection_code"] == "COL-2401"


def test_clients_db_reads_sqlite():
    records = source_connector(SourceName.CLIENTS_DB.value).read()
    assert len(records) == 8
    assert records[0]["client_code"] == "CL-1001"


def test_deliveries_file_reads_parquet():
    records = source_connector(SourceName.DELIVERIES_FILE.value).read()
    assert len(records) == 6
    assert records[0]["delivery_id"] == "DEL-9001"


def test_deliveries_file_reads_csv(tmp_path):
    path = tmp_path / "deliveries.csv"
    path.write_text(
        "delivery_id,collection_code,region,status,promised_date,delivered_at,operation_date\n"
        "DEL-1,COL-2401,North,delivered,2026-12-01,2026-12-01,2026-12-01\n"
    )
    records = source_connector(SourceName.DELIVERIES_FILE.value, str(path)).read()
    assert records[0]["delivery_id"] == "DEL-1"


def test_drivers_json_reads_occurrences():
    records = source_connector(SourceName.DRIVERS_JSON.value).read()
    assert len(records) == 6
    assert records[0]["occurrence_id"] == "OCC-01"


def test_named_origins_split_drivers_routes_and_tickets():
    """The four origins also yield the complementary tables from the same files."""
    drivers = _by_table(source_connector(SourceName.DRIVERS_JSON.value).read_batches())
    assert [row["driver_code"] for row in drivers["drivers"]] == ["DRV-1", "DRV-2", "DRV-3"]
    assert len(drivers["occurrences"]) == 6
    deliveries = _by_table(source_connector(SourceName.DELIVERIES_FILE.value).read_batches())
    assert [row["route_code"] for row in deliveries["routes"]] == ["RT-1", "RT-2", "RT-3"]
    clients = _by_table(source_connector(SourceName.CLIENTS_DB.value).read_batches())
    assert [row["ticket_code"] for row in clients["tickets"]] == ["TCK-1", "TCK-2", "TCK-3"]


def test_a_single_table_origin_uses_the_default_batch():
    """Collections API does not override batches; the base connector yields one slice."""
    batches = source_connector(SourceName.COLLECTIONS_API.value).read_batches()
    assert len(batches) == 1
    assert batches[0].table == "collections"
    assert batches[0].source_format == "json"
    assert len(batches[0].rows) == 10


def _by_table(batches):
    return {batch.table: batch.rows for batch in batches}


def test_missing_clients_db_is_refused(tmp_path):
    with pytest.raises(FileRefusal):
        source_connector(SourceName.CLIENTS_DB.value, str(tmp_path / "missing.sqlite")).read()
