from typing import List, Protocol


class AuditEventRepository(Protocol):
    def list(self) -> List[dict]:
        ...
