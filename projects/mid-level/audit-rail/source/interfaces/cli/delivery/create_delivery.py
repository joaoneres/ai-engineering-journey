from application.use_cases.delivery.create_delivery import CreateDeliveryUseCase
from domain.enums.currency import Currency
from interfaces.cli.fields import date_time
from interfaces.cli.fields import whole_number
from interfaces.cli.records import choose_id
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import select
from interfaces.cli.tables import delivery_table


def run(unit_of_work):
    section("Create delivery")
    address_id = choose_id(
        unit_of_work,
        "Address",
        lambda current: current.addresses.list_all(),
        lambda row: "{id} {street}, {number} — {city}".format(
            id=row.id, street=row.street, number=row.number, city=row.city
        ),
    )
    customer_id = choose_id(
        unit_of_work,
        "Customer",
        lambda current: current.customers.list_all(),
        lambda row: "{id} {name}".format(id=row.id, name=row.full_name),
    )
    driver_id = choose_id(
        unit_of_work,
        "Driver",
        lambda current: current.drivers.list_all(),
        lambda row: "{id} {name}".format(id=row.id, name=row.full_name),
    )
    price = whole_number("Price in cents")
    date = date_time("Date (YYYY-MM-DD or YYYY-MM-DD HH:MM)")
    currency = select("Currency", [item.value for item in Currency])
    delivery = CreateDeliveryUseCase(unit_of_work).execute(
        address_id,
        customer_id,
        driver_id,
        price,
        date,
        currency,
    )
    console.print(delivery_table(delivery, "Delivery created"))
