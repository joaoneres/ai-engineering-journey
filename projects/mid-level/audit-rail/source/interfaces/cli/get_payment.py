from application.use_cases.payment.get_payment import GetPaymentUseCase
from interfaces.cli.fields import positive_int
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import payment_table


def run(unit_of_work):
    section("Consultar pagamento")
    payment_id = positive_int("Id do pagamento")
    payment = GetPaymentUseCase(unit_of_work).execute(payment_id)
    console.print(payment_table(payment))
