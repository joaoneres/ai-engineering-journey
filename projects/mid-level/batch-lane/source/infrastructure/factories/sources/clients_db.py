"""Simulated clients database. Rows come from a SQLite origin, not the lane file."""

import sqlite3
from pathlib import Path

from domain.enums import SourceFormat
from domain.enums import SourceName
from domain.exceptions import FileRefusal
from infrastructure.factories.sources.paths import clients_db_path

_COLUMNS = (
    "client_code",
    "name",
    "segment",
    "city",
    "state",
    "region",
    "active",
)


class ClientsDbConnector:
    name = SourceName.CLIENTS_DB.value
    source_format = SourceFormat.JSON.value
    target_table = "clients"

    def __init__(self, path=None):
        self.path = str(path or clients_db_path())

    def read(self):
        if not Path(self.path).is_file():
            raise FileRefusal("file not found: {0}".format(self.path))
        try:
            connection = sqlite3.connect(self.path)
        except sqlite3.Error as error:
            raise FileRefusal(str(error))
        connection.row_factory = sqlite3.Row
        try:
            rows = connection.execute(
                "SELECT {0} FROM clients".format(", ".join(_COLUMNS))
            ).fetchall()
        except sqlite3.Error as error:
            raise FileRefusal(str(error))
        finally:
            connection.close()
        return [{column: row[column] for column in _COLUMNS} for row in rows]
