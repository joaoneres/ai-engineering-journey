from application.use_cases.occurrence.create_occurrence import CreateOccurrenceUseCase
from domain.enums.delivery_payment_status import DeliveryPaymentStatus
from domain.enums.occurrence_type import OccurrenceType
from interfaces.cli.fields import date_time
from interfaces.cli.fields import required_text
from interfaces.cli.records import choose_id
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import select
from interfaces.cli.tables import occurrence_table


def run(unit_of_work):
    section("Create occurrence")
    delivery_id = choose_id(
        unit_of_work,
        "Delivery",
        lambda current: [
            row
            for row in current.deliveries.list_all()
            if row.payment_status is not DeliveryPaymentStatus.CANCELLED
        ],
        lambda row: "{id} {customer} {status}".format(
            id=row.id,
            customer=row.customer.full_name,
            status=row.payment_status.value,
        ),
    )
    driver_id = choose_id(
        unit_of_work,
        "Driver",
        lambda current: current.drivers.list_all(),
        lambda row: "{id} {name}".format(id=row.id, name=row.full_name),
    )
    occurrence_type = select("Type", [item.value for item in OccurrenceType])
    description = required_text("Description")
    date = date_time("Date (YYYY-MM-DD or YYYY-MM-DD HH:MM)")
    occurrence = CreateOccurrenceUseCase(unit_of_work).execute(
        delivery_id,
        driver_id,
        occurrence_type,
        description,
        date,
    )
    console.print(occurrence_table(occurrence, "Occurrence created"))
