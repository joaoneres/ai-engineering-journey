"""Drivers JSON origin. Occurrences travel with the drivers file in this source."""

from domain.enums import SourceFormat
from domain.enums import SourceName
from infrastructure.files.read_records import read_records
from infrastructure.factories.sources.paths import drivers_json_path


class DriversJsonConnector:
    name = SourceName.DRIVERS_JSON.value
    source_format = SourceFormat.JSON.value
    target_table = "occurrences"

    def __init__(self, path=None):
        self.path = str(path or drivers_json_path())

    def read(self):
        return read_records(self.path, SourceFormat.JSON)
