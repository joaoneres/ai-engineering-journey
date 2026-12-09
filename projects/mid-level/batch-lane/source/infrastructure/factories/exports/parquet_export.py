"""Processed Parquet export. Hive partitions by date, region, status, and domain."""

from domain.enums import ExportFormat
from infrastructure.factories.exports.csv_export import DETAIL_COLUMNS
from infrastructure.files.write_partitions import write_partitioned_parquet


class ParquetExportWriter:
    name = ExportFormat.PARQUET.value

    def write(self, output_directory, detail, version, drop_dates=None):
        write_partitioned_parquet(
            output_directory,
            detail,
            DETAIL_COLUMNS,
            drop_dates=drop_dates,
        )
