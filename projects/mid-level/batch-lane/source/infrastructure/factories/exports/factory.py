"""Pick an export writer by format. The caller does not import the writers."""

from domain.enums import ExportFormat
from domain.exceptions import FileRefusal
from infrastructure.factories.exports.csv_export import CsvExportWriter
from infrastructure.factories.exports.parquet_export import ParquetExportWriter

_WRITERS = {
    ExportFormat.CSV.value: CsvExportWriter,
    ExportFormat.PARQUET.value: ParquetExportWriter,
}


def export_writer(name):
    """Return the writer for that output format."""
    writer = _WRITERS.get(name)
    if writer is None:
        raise FileRefusal("export must be {0}".format(ExportFormat.accepted_label()))
    return writer()


def export_writers():
    """Return the writers used on every consolidated load."""
    return [export_writer(name) for name in _WRITERS]
