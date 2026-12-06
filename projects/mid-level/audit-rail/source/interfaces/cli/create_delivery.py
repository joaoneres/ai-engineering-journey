from application.use_cases.delivery.create_delivery import CreateDeliveryUseCase
from domain.enums.currency import Currency
from interfaces.cli.fields import date_time
from interfaces.cli.fields import positive_int
from interfaces.cli.fields import whole_number
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import select
from interfaces.cli.tables import delivery_table


def run(unit_of_work):
    section("Criar entrega")
    address_id = positive_int("Id do endereço")
    customer_id = positive_int("Id do cliente")
    driver_id = positive_int("Id do motorista")
    price = whole_number("Preço em centavos")
    date = date_time("Data (YYYY-MM-DD ou YYYY-MM-DD HH:MM)")
    currency = select("Moeda", [item.value for item in Currency])
    delivery = CreateDeliveryUseCase(unit_of_work).execute(
        address_id,
        customer_id,
        driver_id,
        price,
        date,
        currency,
    )
    console.print(delivery_table(delivery, "Entrega criada"))
