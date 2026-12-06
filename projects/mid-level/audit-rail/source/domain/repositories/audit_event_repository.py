from typing import List, Protocol


class AuditEventRepository(Protocol):
    def list(self) -> List[dict]:
        ...

    def save(self, event: dict) -> dict:
        ...
