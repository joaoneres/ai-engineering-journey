from application.use_cases.driver.create_driver import CreateDriverUseCase
from interfaces.cli.fields import required_text
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import driver_table


def run(unit_of_work):
    section("Criar motorista")
    full_name = required_text("Nome")
    phone = required_text("Telefone")
    document = required_text("Documento")
    driver = CreateDriverUseCase(unit_of_work).execute(
        full_name,
        phone,
        document,
    )
    console.print(driver_table(driver, "Motorista criado"))
