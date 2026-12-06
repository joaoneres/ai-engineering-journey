from typing import List, Optional, Protocol

from domain.entities.occurrence import Occurrence


class OccurrenceRepository(Protocol):
    def get_by_id(self, occurrence_id: int) -> Optional[Occurrence]:
        ...

    def save(self, occurrence: Occurrence) -> Occurrence:
        ...

    def get_by_delivery(self, delivery_id: int) -> List[Occurrence]:
        ...

    def list_all(self) -> List[Occurrence]:
        ...
