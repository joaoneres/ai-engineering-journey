from application.use_cases.address.create_address import CreateAddressUseCase
from domain.enums.country import Country
from interfaces.cli.fields import required_text
from interfaces.cli.fields import text
from interfaces.cli.fields import whole_number
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import select
from interfaces.cli.tables import address_table


def run(unit_of_work):
    section("Create address")
    street = required_text("Street")
    number = whole_number("Number")
    complement = text("Complement")
    neighborhood = required_text("Neighborhood")
    city = required_text("City")
    state = required_text("State")
    zip_code = required_text("Zip")
    country = select("Country", [item.value for item in Country])
    address = CreateAddressUseCase(unit_of_work).execute(
        street,
        number,
        complement,
        neighborhood,
        city,
        state,
        zip_code,
        country,
    )
    console.print(address_table(address, "Address created"))
