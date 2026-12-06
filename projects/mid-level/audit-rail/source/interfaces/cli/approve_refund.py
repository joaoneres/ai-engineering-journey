from application.use_cases.refund.approve_refund import ApproveRefundUseCase
from domain.exceptions.validation_error import ValidationError
from interfaces.cli.style import ask
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import success
from interfaces.cli.tables import payment_table


def run(unit_of_work):
    section("Aprovar reembolso")
    payment_id = _payment_id(ask("Id do pagamento"))
    if payment_id is None:
        raise ValidationError("Enter a valid payment id.")
    payment = ApproveRefundUseCase(unit_of_work).execute(payment_id)
    console.print(payment_table(payment, "Reembolso aprovado"))
    success(
        "Todos os pagamentos da entrega {delivery} foram reembolsados e a entrega foi cancelada.".format(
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
