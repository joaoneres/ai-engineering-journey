from application.use_cases.audit.record_audit_event import record_audit_event
from application.use_cases.guards import require_id
from domain.entities.occurrence import Occurrence
from domain.enums.occurrence_status import OccurrenceStatus
from domain.enums.parse_enum import parse_enum
from domain.exceptions.business_rule_error import BusinessRuleError
from domain.exceptions.not_found import NotFound
from domain.unit_of_work import UnitOfWork

_NEXT = {
    OccurrenceStatus.OPEN: (
        OccurrenceStatus.RESOLVED,
        OccurrenceStatus.CLOSED,
        OccurrenceStatus.CANCELLED,
    ),
    OccurrenceStatus.RESOLVED: (OccurrenceStatus.CLOSED,),
    OccurrenceStatus.CLOSED: (),
    OccurrenceStatus.CANCELLED: (),
}


class UpdateOccurrenceStatusUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self, occurrence_id: int, status) -> Occurrence:
        require_id(occurrence_id, "Occurrence id")
        status = parse_enum(OccurrenceStatus, status)
        with self._unit_of_work as unit_of_work:
            occurrence = unit_of_work.occurrences.get_by_id(occurrence_id)
            if occurrence is None:
                raise NotFound("Occurrence was not found.")
            allowed = _NEXT.get(occurrence.status, ())
            if status not in allowed:
                if not allowed:
                    raise BusinessRuleError(
                        "An occurrence that is {status} cannot change.".format(
                            status=occurrence.status.value
                        )
                    )
                names = ", ".join(item.value for item in allowed)
                raise BusinessRuleError(
                    "An occurrence that is {status} can only become {names}.".format(
                        status=occurrence.status.value,
                        names=names,
                    )
                )
            previous = occurrence.status
            occurrence.status = status
            saved = unit_of_work.occurrences.save(occurrence)
            unit_of_work.commit()
            record_audit_event(
                unit_of_work,
                "update_occurrence_status",
                "occurrence",
                {"id": saved.id, "status": previous},
                {"id": saved.id, "status": saved.status},
            )
            return saved
