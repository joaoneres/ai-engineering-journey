from application.use_cases.payment.mark_payment_paid import MarkPaymentPaidUseCase
from domain.enums.payment_status import PaymentStatus
from interfaces.cli.fields import date_time
from interfaces.cli.records import choose_id
from interfaces.cli.style import console
from interfaces.cli.style import money
from interfaces.cli.style import section
from interfaces.cli.tables import payment_table


def run(unit_of_work):
    section("Mark payment as paid")
    payment_id = choose_id(
        unit_of_work,
        "Payment",
        lambda current: [
            row
            for row in current.payments.list_all()
            if row.status is PaymentStatus.PENDING
        ],
        _payment_label,
    )
    paid_at = date_time("Paid at (YYYY-MM-DD or YYYY-MM-DD HH:MM)")
    payment = MarkPaymentPaidUseCase(unit_of_work).execute(payment_id, paid_at)
    console.print(payment_table(payment, "Payment marked as paid"))


def _payment_label(row):
    return "{id} delivery {delivery} {amount} {status}".format(
        id=row.id,
        delivery=row.delivery.id,
        amount=money(row.currency, row.amount),
        status=row.status.value,
    )
