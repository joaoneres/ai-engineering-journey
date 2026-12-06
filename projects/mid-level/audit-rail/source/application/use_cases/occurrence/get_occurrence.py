from application.use_cases.audit.record_audit_event import record_audit_event
from application.use_cases.guards import require_id
from domain.entities.occurrence import Occurrence
from domain.exceptions.not_found import NotFound
from domain.unit_of_work import UnitOfWork


class GetOccurrenceUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self, occurrence_id: int) -> Occurrence:
        require_id(occurrence_id, "Occurrence id")
        with self._unit_of_work as unit_of_work:
            occurrence = unit_of_work.occurrences.get_by_id(occurrence_id)
            record_audit_event(
                unit_of_work,
                "get_occurrence",
                "occurrence",
                None,
                None if occurrence is None else {"id": occurrence.id},
            )
            if occurrence is None:
                raise NotFound("Occurrence was not found.")
            return occurrence
