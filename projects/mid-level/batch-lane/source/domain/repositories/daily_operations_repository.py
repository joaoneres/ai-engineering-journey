from typing import Protocol


class DailyOperationsRepository(Protocol):
    def list_collections(self):
        ...

    def list_deliveries(self):
        ...

    def list_occurrences(self):
        ...

    def replace_date(self, day, rows):
        ...

    def list_all(self):
        ...
