from application.use_cases.refund.approve_refund import ApproveRefundUseCase
from interfaces.cli.style import ask
from interfaces.cli.style import error
from interfaces.cli.style import section
from interfaces.cli.style import success


def run(unit_of_work):
    section("Approve refund")
    payment_id = _payment_id(ask("Payment id"))
    if payment_id is None:
        error("Enter a valid payment id.")
        return
    payment = ApproveRefundUseCase(unit_of_work).execute(payment_id)
    success(
        "Refund approved. Payment {id} is refunded and delivery {delivery} is cancelled.".format(
            id=payment.id,
            delivery=payment.delivery.id,
        )
    )


def _payment_id(value):
    if not value.isdigit():
        return None
    payment_id = int(value)
    if payment_id < 1:
        return None
    return payment_id
