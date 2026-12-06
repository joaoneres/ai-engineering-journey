from application.use_cases.delivery.get_delivery import GetDeliveryUseCase
from interfaces.cli.records import choose_id
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import delivery_table


def run(unit_of_work):
    section("Get delivery")
    delivery_id = choose_id(
        unit_of_work,
        "Delivery",
        lambda current: current.deliveries.list_all(),
        lambda row: "{id} {customer} {status}".format(
            id=row.id,
            customer=row.customer.full_name,
            status=row.payment_status.value,
        ),
    )
    delivery = GetDeliveryUseCase(unit_of_work).execute(delivery_id)
    console.print(delivery_table(delivery))
