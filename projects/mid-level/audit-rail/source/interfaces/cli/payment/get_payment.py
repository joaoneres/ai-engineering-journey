from application.use_cases.payment.get_payment import GetPaymentUseCase
from interfaces.cli.records import choose_id
from interfaces.cli.style import console
from interfaces.cli.style import money
from interfaces.cli.style import section
from interfaces.cli.tables import payment_table


def run(unit_of_work):
    section("Get payment")
    payment_id = choose_id(
        unit_of_work,
        "Payment",
        lambda current: current.payments.list_all(),
        lambda row: "{id} delivery {delivery} {amount} {status}".format(
            id=row.id,
            delivery=row.delivery.id,
            amount=money(row.currency, row.amount),
            status=row.status.value,
        ),
    )
    payment = GetPaymentUseCase(unit_of_work).execute(payment_id)
    console.print(payment_table(payment))
