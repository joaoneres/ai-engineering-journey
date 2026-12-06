from application.use_cases.payment.create_payment import CreatePaymentUseCase
from domain.enums.currency import Currency
from domain.enums.payment_method import PaymentMethod
from domain.enums.payment_status import PaymentStatus
from interfaces.cli.fields import date_time
from interfaces.cli.fields import positive_int
from interfaces.cli.fields import whole_number
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import select
from interfaces.cli.tables import payment_table


def run(unit_of_work):
    section("Criar pagamento")
    delivery_id = positive_int("Id da entrega")
    method = select("Método", [item.value for item in PaymentMethod])
    amount = whole_number("Valor em centavos")
    status = select(
        "Status",
        [PaymentStatus.PENDING.value, PaymentStatus.PAID.value],
    )
    paid_at = None
    if status == PaymentStatus.PAID.value:
        paid_at = date_time("Pago em (YYYY-MM-DD ou YYYY-MM-DD HH:MM)")
    currency = select("Moeda", [item.value for item in Currency])
    payment = CreatePaymentUseCase(unit_of_work).execute(
        delivery_id,
        method,
        amount,
        status,
        paid_at,
        currency,
    )
    console.print(payment_table(payment, "Pagamento criado"))
