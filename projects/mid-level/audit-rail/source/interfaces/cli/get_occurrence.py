from application.use_cases.occurrence.get_occurrence import GetOccurrenceUseCase
from interfaces.cli.fields import positive_int
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import occurrence_table


def run(unit_of_work):
    section("Consultar ocorrência")
    occurrence_id = positive_int("Id da ocorrência")
    occurrence = GetOccurrenceUseCase(unit_of_work).execute(occurrence_id)
    console.print(occurrence_table(occurrence))
