from application.use_cases.refund.approve_refund import ApproveRefundUseCase
from interfaces.cli.style import ask
from interfaces.cli.style import section
from interfaces.cli.style import success


def run(unit_of_work):
    section("Approve refund")
    value = ask("Payment id")
    payment = ApproveRefundUseCase(unit_of_work).execute(int(value))
    success(
        "Refund approved. Payment {id} is refunded and delivery {delivery} is cancelled.".format(
            id=payment.id,
            delivery=payment.delivery.id,
        )
    )
