from typing import Protocol


class LineageRepository(Protocol):
    def upsert(self, row):
        ...

    def get(self, target_table, code):
        ...

    def list_all(self):
        ...
