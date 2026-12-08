from typing import Protocol


class SourceCheckpointRepository(Protocol):
    def get(self, source_name):
        ...

    def upsert(self, checkpoint):
        ...

    def list_all(self):
        ...
