from typing import Protocol


class ChangeAuditRepository(Protocol):
    def append(self, row):
        ...

    def list_all(self):
        ...

    def list_for(self, target_table, code):
        ...
