"""Simulated collections API. The payload is a JSON file served as the origin."""

from domain.enums import SourceFormat
from domain.enums import SourceName
from infrastructure.files.read_records import read_records
from infrastructure.factories.sources.origin_connector import OriginConnector
from infrastructure.factories.sources.paths import collections_api_path


class CollectionsApiConnector(OriginConnector):
    name = SourceName.COLLECTIONS_API.value
    source_format = SourceFormat.JSON.value
    target_table = "collections"

    def __init__(self, path=None):
        self.path = str(path or collections_api_path())

    def read(self):
        return read_records(self.path, SourceFormat.JSON)
