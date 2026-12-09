from typing import Protocol


class OperationalRecordRepository(Protocol):
    def find_id(self, table, code):
        ...

    def get(self, table, code):
        ...

    def insert(self, table, values):
        ...

    def list_all(self, table):
        ...

    def list_codes(self, table):
        ...

    def lookup(self, table, code, column):
        ...

    def update(self, table, values):
        ...

    def mark_deleted(self, table, code):
        ...
