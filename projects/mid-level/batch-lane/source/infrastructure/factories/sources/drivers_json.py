"""Drivers JSON origin. Drivers and occurrences travel in the same file."""

import json
from pathlib import Path

from domain.enums import SourceFormat
from domain.enums import SourceName
from domain.entities.origin_slice import OriginSlice
from domain.exceptions import FileRefusal
from infrastructure.factories.sources.origin_connector import OriginConnector
from infrastructure.factories.sources.paths import drivers_json_path

_TABLES = ("drivers", "routes", "occurrences")


class DriversJsonConnector(OriginConnector):
    name = SourceName.DRIVERS_JSON.value
    source_format = SourceFormat.JSON.value
    target_table = "occurrences"

    def __init__(self, path=None):
        self.path = str(path or drivers_json_path())

    def read(self):
        for batch in self.read_batches():
            if batch.table == "occurrences":
                return batch.rows
        return []

    def read_batches(self):
        try:
            payload = json.loads(Path(self.path).read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise FileRefusal(str(error))
        if isinstance(payload, list):
            return (OriginSlice("occurrences", payload, self.source_format),)
        if not isinstance(payload, dict):
            raise FileRefusal("json must be an object or a list of objects")
        batches = []
        for table in _TABLES:
            rows = payload.get(table)
            if rows is None:
                continue
            if not isinstance(rows, list) or not all(
                isinstance(item, dict) for item in rows
            ):
                raise FileRefusal("json must be an object or a list of objects")
            batches.append(OriginSlice(table, rows, self.source_format))
        return tuple(batches)
