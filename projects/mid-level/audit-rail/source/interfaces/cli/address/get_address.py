from application.use_cases.address.get_address import GetAddressUseCase
from interfaces.cli.records import choose_id
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import address_table


def run(unit_of_work):
    section("Get address")
    address_id = choose_id(
        unit_of_work,
        "Address",
        lambda current: current.addresses.list_all(),
        lambda row: "{id} {street}, {number}".format(
            id=row.id, street=row.street, number=row.number
        ),
    )
    address = GetAddressUseCase(unit_of_work).execute(address_id)
    console.print(address_table(address))
