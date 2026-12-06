from application.use_cases.driver.get_driver import GetDriverUseCase
from interfaces.cli.records import choose_id
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import driver_table


def run(unit_of_work):
    section("Get driver")
    driver_id = choose_id(
        unit_of_work,
        "Driver",
        lambda current: current.drivers.list_all(),
        lambda row: "{id} {name}".format(id=row.id, name=row.full_name),
    )
    driver = GetDriverUseCase(unit_of_work).execute(driver_id)
    console.print(driver_table(driver))
