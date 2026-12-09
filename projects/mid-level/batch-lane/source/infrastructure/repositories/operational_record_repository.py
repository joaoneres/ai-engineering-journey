from domain.services.catalog import DESTINATIONS
from infrastructure.databases.sqlite import TABLES


class OperationalRecordRepository:
    def __init__(self, manager):
        self._manager = manager

    def find_id(self, table, code):
        column = self._code_column(table)
        rows = self._manager.query(
            "SELECT id FROM {0} WHERE {1} = ?".format(table, column),
            [code],
        )
        if not rows:
            return None
        return rows[0]["id"]

    def get(self, table, code):
        column = self._code_column(table)
        rows = self._manager.query(
            "SELECT * FROM {0} WHERE {1} = ?".format(table, column),
            [code],
        )
        if not rows:
            return None
        return rows[0]

    def list_all(self, table):
        self._code_column(table)
        return self._manager.query(
            "SELECT * FROM {0} WHERE deleted = 0 ORDER BY id".format(table)
        )

    def list_codes(self, table):
        column = self._code_column(table)
        rows = self._manager.query(
            "SELECT {0} AS code FROM {1}".format(column, table)
        )
        return {row["code"] for row in rows}

    def lookup(self, table, code, column):
        code_column = self._code_column(table)
        if not column.replace("_", "").isalnum():
            raise ValueError("Invalid column: {0}".format(column))
        rows = self._manager.query(
            "SELECT {0} AS value FROM {1} WHERE {2} = ?".format(
                column, table, code_column
            ),
            [code],
        )
        if not rows:
            return None
        return rows[0]["value"]

    def update(self, table, values):
        code_column = self._code_column(table)
        code = values[code_column]
        columns = [column for column in values if column != code_column]
        for column in columns:
            if not column.replace("_", "").isalnum():
                raise ValueError("Invalid column: {0}".format(column))
        assignments = ", ".join("{0} = ?".format(column) for column in columns)
        self._manager.execute(
            "UPDATE {0} SET {1} WHERE {2} = ?".format(table, assignments, code_column),
            [values[column] for column in columns] + [code],
        )

    def mark_deleted(self, table, code):
        column = self._code_column(table)
        self._manager.execute(
            "UPDATE {0} SET deleted = 1 WHERE {1} = ?".format(table, column),
            [code],
        )

    def insert(self, table, values):
        self._code_column(table)
        columns = list(values)
        for column in columns:
            if not column.replace("_", "").isalnum():
                raise ValueError("Invalid column: {0}".format(column))
        placeholders = ", ".join(["?"] * len(columns))
        column_list = ", ".join(columns)
        self._manager.execute(
            "INSERT INTO {0} ({1}) VALUES ({2})".format(table, column_list, placeholders),
            [values[column] for column in columns],
        )

    @staticmethod
    def _code_column(table):
        if table not in DESTINATIONS:
            raise ValueError("Unknown destination: {0}".format(table))
        return TABLES[table]
