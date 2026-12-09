"""Deliveries file origin. CSV or Parquet, same reader the attach path uses."""

from pathlib import Path

from domain.enums import SourceFormat
from domain.enums import SourceName
from domain.entities.origin_slice import OriginSlice
from domain.exceptions import FileRefusal
from infrastructure.files.read_records import read_records
from infrastructure.factories.sources.origin_connector import OriginConnector
from infrastructure.factories.sources.paths import deliveries_file_path


class DeliveriesFileConnector(OriginConnector):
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

    def read_batches(self):
        batches = [
            OriginSlice(self.target_table, self.read(), self.source_format),
        ]
        sibling, source_format = _routes_file(self.path)
        if sibling is not None:
            batches.append(
                OriginSlice(
                    "routes",
                    read_records(str(sibling), source_format),
                    source_format.value,
                )
            )
        return tuple(batches)


def _routes_file(path):
    folder = Path(path).parent
    for name in ("routes.csv", "routes.parquet"):
        sibling = folder / name
        if sibling.is_file():
            source_format = SourceFormat.from_suffix(sibling.suffix)
            if source_format is not None:
                return sibling, source_format
    return None, None
