from application.use_cases.driver.create_driver import CreateDriverUseCase
from interfaces.cli.fields import required_text
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import driver_table


def run(unit_of_work):
    section("Create driver")
    full_name = required_text("Name")
    phone = required_text("Phone")
    document = required_text("Document")
    driver = CreateDriverUseCase(unit_of_work).execute(
        full_name,
        phone,
        document,
    )
    console.print(driver_table(driver, "Driver created"))
