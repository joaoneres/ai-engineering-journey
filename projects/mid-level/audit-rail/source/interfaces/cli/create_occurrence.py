from application.use_cases.occurrence.create_occurrence import CreateOccurrenceUseCase
from domain.enums.occurrence_type import OccurrenceType
from interfaces.cli.fields import date_time
from interfaces.cli.fields import positive_int
from interfaces.cli.fields import required_text
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import select
from interfaces.cli.tables import occurrence_table


def run(unit_of_work):
    section("Criar ocorrência")
    delivery_id = positive_int("Id da entrega")
    driver_id = positive_int("Id do motorista")
    occurrence_type = select("Tipo", [item.value for item in OccurrenceType])
    description = required_text("Descrição")
    date = date_time("Data (YYYY-MM-DD ou YYYY-MM-DD HH:MM)")
    occurrence = CreateOccurrenceUseCase(unit_of_work).execute(
        delivery_id,
        driver_id,
        occurrence_type,
        description,
        date,
    )
    console.print(occurrence_table(occurrence, "Ocorrência criada"))
