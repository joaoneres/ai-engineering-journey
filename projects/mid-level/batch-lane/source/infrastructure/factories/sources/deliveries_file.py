"""Deliveries file origin. CSV or Parquet, same reader the attach path uses."""

from pathlib import Path

from domain.enums import SourceFormat
from domain.enums import SourceName
from domain.exceptions import FileRefusal
from infrastructure.files.read_records import read_records
from infrastructure.factories.sources.paths import deliveries_file_path


class DeliveriesFileConnector:
    name = SourceName.DELIVERIES_FILE.value
    target_table = "deliveries"

    def __init__(self, path=None):
        self.path = str(path or deliveries_file_path())
        source_format = SourceFormat.from_suffix(Path(self.path).suffix)
        if source_format is None:
            raise FileRefusal("deliveries file must be csv or parquet")
        self.source_format = source_format.value

    def read(self):
        return read_records(self.path, SourceFormat(self.source_format))
