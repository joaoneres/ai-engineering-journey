"""Tests that the export factory returns the CSV and Parquet writers."""

import pytest

from domain.enums import ExportFormat
from domain.exceptions import FileRefusal
from infrastructure.factories.exports import export_writer
from infrastructure.factories.exports import export_writers


def test_unknown_export_is_refused():
    with pytest.raises(FileRefusal):
        export_writer("xlsx")


def test_export_writers_are_csv_then_parquet():
    writers = export_writers()
    assert [writer.name for writer in writers] == [
        ExportFormat.CSV.value,
        ExportFormat.PARQUET.value,
    ]
