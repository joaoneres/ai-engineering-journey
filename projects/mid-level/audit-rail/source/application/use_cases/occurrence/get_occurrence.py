from typing import Optional

from domain.entities.occurrence import Occurrence
from domain.unit_of_work import UnitOfWork


class GetOccurrenceUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self, occurrence_id: int) -> Optional[Occurrence]:
        with self._unit_of_work as unit_of_work:
            return unit_of_work.occurrences.get_by_id(occurrence_id)
