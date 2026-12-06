from application.use_cases.address.find_address_by_zip_country_number import (
    FindAddressByZipCountryNumberUseCase,
)
from domain.enums.country import Country
from interfaces.cli.fields import required_text
from interfaces.cli.fields import whole_number
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import select
from interfaces.cli.tables import address_table


def run(unit_of_work):
    section("Buscar endereço")
    zip_code = required_text("CEP")
    country = select("País", [item.value for item in Country])
    number = whole_number("Número")
    address = FindAddressByZipCountryNumberUseCase(unit_of_work).execute(
        zip_code,
        country,
        number,
    )
    console.print(address_table(address))
