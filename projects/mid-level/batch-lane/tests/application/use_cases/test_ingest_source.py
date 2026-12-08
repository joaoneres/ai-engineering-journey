"""Tests that a named origin lands in raw_intake as ingestion."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from application.use_cases.attach_file import attach_file
from application.use_cases.ingest_source import ingest_source
from application.use_cases.run_job import run_job
from domain.enums import SourceName
from domain.exceptions import FileRefusal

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
