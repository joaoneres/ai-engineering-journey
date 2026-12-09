from typing import Protocol


class DailyOperationsRepository(Protocol):
    def list_collections(self):
        ...

    def list_deliveries(self):
        ...

    def list_occurrences(self):
        ...

    def has_date(self, day):
        ...

    def replace_date(self, day, rows):
        ...

    def list_dates(self):
        ...

    def list_dates_for(self, column, value):
        ...

    def drop_date(self, day):
        ...

    def list_all(self):
        ...
