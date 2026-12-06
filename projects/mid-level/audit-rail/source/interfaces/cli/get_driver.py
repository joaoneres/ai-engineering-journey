from application.use_cases.driver.get_driver import GetDriverUseCase
from interfaces.cli.fields import positive_int
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import driver_table


def run(unit_of_work):
    section("Consultar motorista")
    driver_id = positive_int("Id do motorista")
    driver = GetDriverUseCase(unit_of_work).execute(driver_id)
    console.print(driver_table(driver))
