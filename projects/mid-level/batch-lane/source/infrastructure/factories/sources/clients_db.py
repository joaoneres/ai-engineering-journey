"""Simulated clients database. Rows come from a SQLite origin, not the lane file."""

import sqlite3
from pathlib import Path

from domain.enums import SourceFormat
from domain.enums import SourceName
from domain.entities.origin_slice import OriginSlice
from domain.exceptions import FileRefusal
from infrastructure.factories.sources.origin_connector import OriginConnector
from infrastructure.factories.sources.paths import clients_db_path

_CLIENT_COLUMNS = (
    "client_code",
    "name",
    "segment",
    "city",
    "state",
    "region",
    "active",
)

_TICKET_COLUMNS = (
    "ticket_code",
    "client_code",
    "region",
)


class ClientsDbConnector(OriginConnector):
    name = SourceName.CLIENTS_DB.value
    source_format = SourceFormat.JSON.value
    target_table = "clients"

    def __init__(self, path=None):
        self.path = str(path or clients_db_path())

    def read(self):
        return self._read_table("clients", _CLIENT_COLUMNS)

    def read_batches(self):
        batches = [OriginSlice("clients", self.read(), self.source_format)]
        tickets = self._read_table("tickets", _TICKET_COLUMNS, missing_ok=True)
        if tickets:
            batches.append(OriginSlice("tickets", tickets, self.source_format))
        return tuple(batches)

    def _read_table(self, table, columns, missing_ok=False):
        if not Path(self.path).is_file():
            raise FileRefusal("file not found: {0}".format(self.path))
        try:
            connection = sqlite3.connect(self.path)
        except sqlite3.Error as error:
            raise FileRefusal(str(error))
        connection.row_factory = sqlite3.Row
        try:
            rows = connection.execute(
                "SELECT {0} FROM {1}".format(", ".join(columns), table)
            ).fetchall()
        except sqlite3.Error as error:
            if missing_ok:
                return []
            raise FileRefusal(str(error))
        finally:
            connection.close()
        return [{column: row[column] for column in columns} for row in rows]
