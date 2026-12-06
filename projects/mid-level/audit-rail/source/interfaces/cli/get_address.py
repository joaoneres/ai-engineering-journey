from application.use_cases.address.get_address import GetAddressUseCase
from interfaces.cli.fields import positive_int
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import address_table


def run(unit_of_work):
    section("Consultar endereço")
    address_id = positive_int("Id do endereço")
    address = GetAddressUseCase(unit_of_work).execute(address_id)
    console.print(address_table(address))
