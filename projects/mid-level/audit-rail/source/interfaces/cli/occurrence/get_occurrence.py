from application.use_cases.occurrence.get_occurrence import GetOccurrenceUseCase
from interfaces.cli.records import choose_id
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import occurrence_table


def run(unit_of_work):
    section("Get occurrence")
    occurrence_id = choose_id(
        unit_of_work,
        "Occurrence",
        lambda current: current.occurrences.list_all(),
        lambda row: "{id} {kind} {status}".format(
            id=row.id, kind=row.type.value, status=row.status.value
        ),
    )
    occurrence = GetOccurrenceUseCase(unit_of_work).execute(occurrence_id)
    console.print(occurrence_table(occurrence))
