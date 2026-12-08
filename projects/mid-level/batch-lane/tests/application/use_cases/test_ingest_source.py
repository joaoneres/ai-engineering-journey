"""Tests that a named origin lands in raw_intake as ingestion."""

import shutil
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from application.use_cases.attach_file import attach_file
from application.use_cases.ingest_source import ingest_source
from application.use_cases.run_job import run_job
from domain.enums import SourceName
from domain.exceptions import FileRefusal
from infrastructure.factories.sources.paths import clients_db_path

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "data" / "sources" / "raw"
START = datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)


def test_unknown_source_inserts_nothing(tmp_path):
    database = str(tmp_path / "lane.sqlite")
    with pytest.raises(FileRefusal):
        ingest_source(database, "tickets")
    assert not Path(database).exists()


def test_four_origins_load_with_units_attach(database, rows, counts):
    """The four named origins plus units attach load in one pass."""
    ingest_source(database, SourceName.DRIVERS_JSON.value, clock=lambda: START)
    ingest_source(database, SourceName.DELIVERIES_FILE.value, clock=lambda: START)
    ingest_source(database, SourceName.COLLECTIONS_API.value, clock=lambda: START)
    ingest_source(database, SourceName.CLIENTS_DB.value, clock=lambda: START)
    attach_file(database, str(RAW / "units.csv"), "units", clock=lambda: START)
    result = run_job(database, clock=lambda: START + timedelta(minutes=1))
    assert result["rows_rejected"] == 0
    found = counts()
    assert found["clients"] == 8
    assert found["units"] == 5
    assert found["collections"] == 10
    assert found["deliveries"] == 6
    assert found["occurrences"] == 6
    intake = rows("SELECT source_format, target_table FROM raw_intake")
    by_table = {row["target_table"]: row["source_format"] for row in intake}
    assert by_table["clients"] == "json"
    assert by_table["collections"] == "json"
    assert by_table["deliveries"] == "parquet"
    assert by_table["occurrences"] == "json"
    log = rows("SELECT stage FROM run_log WHERE stage = 'ingestion'")
    assert len(log) == 5
    checkpoints = rows("SELECT source_name FROM source_checkpoint ORDER BY source_name")
    assert [row["source_name"] for row in checkpoints] == [
        "clients_db",
        "collections_api",
        "deliveries_file",
        "drivers_json",
    ]


def test_second_ingest_skips_codes_already_seen(database, rows):
    """A later load of the same origin does not enqueue the same business codes."""
    first = ingest_source(database, SourceName.CLIENTS_DB.value, clock=lambda: START)
    point = rows(
        "SELECT last_point FROM source_checkpoint WHERE source_name = 'clients_db'"
    )[0]["last_point"]
    second = ingest_source(database, SourceName.CLIENTS_DB.value, clock=lambda: START)
    assert first == 8
    assert second == 0
    intake = rows("SELECT COUNT(*) AS total FROM raw_intake WHERE target_table = 'clients'")
    assert intake[0]["total"] == 8
    log = rows(
        "SELECT detail, rows_read, rows_written, execution_version FROM run_log "
        "WHERE stage = 'ingestion' ORDER BY id"
    )
    assert log[0]["detail"] == "batch"
    assert log[0]["rows_read"] == 8
    assert log[0]["rows_written"] == 8
    assert log[1]["detail"] == "incremental"
    assert log[1]["rows_read"] == 8
    assert log[1]["rows_written"] == 0
    checkpoint = rows(
        "SELECT last_point, quantity, status, batch_id, interval_start, interval_end "
        "FROM source_checkpoint WHERE source_name = 'clients_db'"
    )[0]
    assert checkpoint["last_point"] == point
    assert checkpoint["quantity"] == 0
    assert checkpoint["status"] == "succeeded"
    assert checkpoint["batch_id"] == log[1]["execution_version"]
    assert checkpoint["interval_start"]
    assert checkpoint["interval_end"]


def test_incremental_ingest_enqueues_only_the_new_code(database, rows, tmp_path):
    """A new business code after the batch load is the only pending row."""
    ingest_source(database, SourceName.CLIENTS_DB.value, clock=lambda: START)
    copy = tmp_path / "clients.sqlite"
    shutil.copy(str(clients_db_path()), str(copy))
    connection = sqlite3.connect(str(copy))
    connection.execute(
        "INSERT INTO clients VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("CL-1999", "New Dock", "retail", "Manaus", "AM", "North", "true"),
    )
    connection.commit()
    connection.close()
    added = ingest_source(
        database,
        SourceName.CLIENTS_DB.value,
        path=str(copy),
        clock=lambda: START,
    )
    assert added == 1
    payload = rows(
        "SELECT raw_payload FROM raw_intake WHERE target_table = 'clients' ORDER BY id DESC LIMIT 1"
    )[0]["raw_payload"]
    assert "CL-1999" in payload
    checkpoint = rows(
        "SELECT last_point, quantity FROM source_checkpoint WHERE source_name = 'clients_db'"
    )[0]
    assert checkpoint["last_point"] == "CL-1999"
    assert checkpoint["quantity"] == 1

