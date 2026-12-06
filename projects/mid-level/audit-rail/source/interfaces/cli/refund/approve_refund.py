from application.use_cases.refund.approve_refund import ApproveRefundUseCase
from domain.enums.delivery_payment_status import DeliveryPaymentStatus
from domain.enums.payment_status import PaymentStatus
from interfaces.cli.records import choose_id
from interfaces.cli.style import console
from interfaces.cli.style import money
from interfaces.cli.style import section
from interfaces.cli.style import success
from interfaces.cli.tables import payment_table


def _refundable(current):
    rows = []
    for row in current.payments.list_all():
        if row.status is not PaymentStatus.PAID:
            continue
        if row.delivery.payment_status is DeliveryPaymentStatus.CANCELLED:
            continue
        counted = sum(
            payment.amount
            for payment in current.payments.get_by_delivery(row.delivery.id)
            if payment.status is not PaymentStatus.CANCELLED
        )
        if counted == row.delivery.price:
            rows.append(row)
    return rows


def run(unit_of_work):
    section("Approve refund")
    payment_id = choose_id(
        unit_of_work,
        "Payment",
        _refundable,
        lambda row: "{id} delivery {delivery} {amount} {status}".format(
            id=row.id,
            delivery=row.delivery.id,
            amount=money(row.currency, row.amount),
            status=row.status.value,
        ),
    )
    payment = ApproveRefundUseCase(unit_of_work).execute(payment_id)
    console.print(payment_table(payment, "Refund approved"))
    success(
        "Every payment of delivery {delivery} was refunded and the delivery was cancelled.".format(
            delivery=payment.delivery.id,
        )
    )
