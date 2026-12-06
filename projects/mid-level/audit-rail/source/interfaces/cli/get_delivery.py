from application.use_cases.delivery.get_delivery import GetDeliveryUseCase
from interfaces.cli.fields import positive_int
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import delivery_table


def run(unit_of_work):
    section("Consultar entrega")
    delivery_id = positive_int("Id da entrega")
    delivery = GetDeliveryUseCase(unit_of_work).execute(delivery_id)
    console.print(delivery_table(delivery))
