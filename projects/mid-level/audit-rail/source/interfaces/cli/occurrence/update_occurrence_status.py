from application.use_cases.occurrence.update_occurrence_status import (
    UpdateOccurrenceStatusUseCase,
)
from domain.enums.occurrence_status import OccurrenceStatus
from domain.exceptions.business_rule_error import BusinessRuleError
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import select
from interfaces.cli.style import warning
from interfaces.cli.tables import occurrence_table

_NEXT = {
    OccurrenceStatus.OPEN: (
        OccurrenceStatus.RESOLVED,
        OccurrenceStatus.CLOSED,
        OccurrenceStatus.CANCELLED,
    ),
    OccurrenceStatus.RESOLVED: (OccurrenceStatus.CLOSED,),
}


def run(unit_of_work):
    section("Update occurrence status")
    with unit_of_work as current:
        rows = current.occurrences.list_all()
    rows = [row for row in rows if row.status in _NEXT]
    if not rows:
        warning("There is no occurrence to update.")
        return
    options = {
        "{id} {kind} {status}".format(
            id=row.id, kind=row.type.value, status=row.status.value
        ): row
        for row in rows
    }
    current_row = options[select("Occurrence", list(options))]
    allowed = _NEXT.get(current_row.status, ())
    if not allowed:
        raise BusinessRuleError(
            "An occurrence that is {status} cannot change.".format(
                status=current_row.status.value
            )
        )
    status = select("Status", [item.value for item in allowed])
    occurrence = UpdateOccurrenceStatusUseCase(unit_of_work).execute(
        current_row.id, status
    )
    console.print(occurrence_table(occurrence, "Occurrence updated"))
