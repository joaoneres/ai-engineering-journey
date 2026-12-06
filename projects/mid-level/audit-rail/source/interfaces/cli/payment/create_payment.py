from application.use_cases.payment.create_payment import CreatePaymentUseCase
from domain.enums.delivery_payment_status import DeliveryPaymentStatus
from domain.enums.payment_method import PaymentMethod
from domain.enums.payment_status import PaymentStatus
from interfaces.cli.fields import date_time
from interfaces.cli.fields import whole_number
from interfaces.cli.records import choose_id
from interfaces.cli.style import console
from interfaces.cli.style import money
from interfaces.cli.style import section
from interfaces.cli.style import select
from interfaces.cli.tables import payment_table


def run(unit_of_work):
    section("Create payment")
    delivery_id = choose_id(
        unit_of_work,
        "Delivery",
        _open_deliveries,
        _delivery_label,
    )
    method = select("Method", [item.value for item in PaymentMethod])
    amount = whole_number("Amount in cents")
    status = select(
        "Status",
        [PaymentStatus.PENDING.value, PaymentStatus.PAID.value],
    )
    paid_at = None
    if status == PaymentStatus.PAID.value:
        paid_at = date_time("Paid at (YYYY-MM-DD or YYYY-MM-DD HH:MM)")
    payment = CreatePaymentUseCase(unit_of_work).execute(
        delivery_id,
        method,
        amount,
        status,
        paid_at,
    )
    console.print(payment_table(payment, "Payment created"))


def _open_deliveries(current):
    rows = []
    for row in current.deliveries.list_all():
        if row.payment_status is not DeliveryPaymentStatus.PENDING:
            continue
        counted = _counted(current.payments.get_by_delivery(row.id))
        if counted < row.price:
            rows.append(row)
    return rows


def _counted(payments):
    return sum(
        payment.amount
        for payment in payments
        if payment.status is not PaymentStatus.CANCELLED
    )


def _delivery_label(row):
    return "{id} {customer} {status} {amount}".format(
        id=row.id,
        customer=row.customer.full_name,
        status=row.payment_status.value,
        amount=money(row.currency, row.price),
    )
