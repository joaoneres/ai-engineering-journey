from domain.enums.delivery_payment_status import DeliveryPaymentStatus
from domain.enums.occurrence_status import OccurrenceStatus
from domain.enums.payment_status import PaymentStatus
from interfaces.cli.style import TITLE
from interfaces.cli.style import money
from interfaces.cli.style import table

_DELIVERY_STATUS = {
    DeliveryPaymentStatus.PAID: "green",
    DeliveryPaymentStatus.PENDING: "yellow",
    DeliveryPaymentStatus.CANCELLED: "red",
}
_PAYMENT_STATUS = {
    PaymentStatus.PAID: "green",
    PaymentStatus.PENDING: "yellow",
    PaymentStatus.CANCELLED: "red",
    PaymentStatus.REFUNDED: "magenta",
}
_OCCURRENCE_STATUS = {
    OccurrenceStatus.OPEN: "yellow",
    OccurrenceStatus.RESOLVED: "green",
    OccurrenceStatus.CLOSED: "blue",
    OccurrenceStatus.CANCELLED: "red",
}


def delivery_table(delivery, title="Entrega"):
    grid = table(title)
    grid.add_column("id", justify="right", style=TITLE)
    grid.add_column("status")
    grid.add_column("cliente")
    grid.add_column("motorista")
    grid.add_column("data")
    grid.add_column("valor", justify="right")
    grid.add_row(
        str(delivery.id),
        _colored(delivery.payment_status, _DELIVERY_STATUS),
        delivery.customer.full_name,
        delivery.driver.full_name,
        delivery.date.strftime("%Y-%m-%d"),
        money(delivery.currency, delivery.price),
    )
    return grid


def payment_table(payment, title="Pagamento"):
    paid_at = "—" if payment.paid_at is None else payment.paid_at.strftime("%Y-%m-%d %H:%M")
    grid = table(title)
    grid.add_column("id", justify="right", style=TITLE)
    grid.add_column("método")
    grid.add_column("status")
    grid.add_column("entrega", justify="right")
    grid.add_column("valor", justify="right")
    grid.add_column("pago em")
    grid.add_column("reembolsado")
    grid.add_row(
        str(payment.id),
        payment.method,
        _colored(payment.status, _PAYMENT_STATUS),
        str(payment.delivery.id),
        money(payment.currency, payment.amount),
        paid_at,
        "sim" if payment.refunded else "não",
    )
    return grid


def customer_table(customer, title="Cliente"):
    grid = table(title)
    grid.add_column("id", justify="right", style=TITLE)
    grid.add_column("nome")
    grid.add_column("e-mail")
    grid.add_column("telefone")
    grid.add_column("idade", justify="right")
    grid.add_column("documento")
    grid.add_row(
        str(customer.id),
        customer.full_name,
        customer.email,
        customer.phone,
        str(customer.age),
        customer.document,
    )
    return grid


def driver_table(driver, title="Motorista"):
    grid = table(title)
    grid.add_column("id", justify="right", style=TITLE)
    grid.add_column("nome")
    grid.add_column("telefone")
    grid.add_column("documento")
    grid.add_row(
        str(driver.id),
        driver.full_name,
        driver.phone,
        driver.document,
    )
    return grid


def address_table(address, title="Endereço"):
    grid = table(title)
    grid.add_column("id", justify="right", style=TITLE)
    grid.add_column("rua")
    grid.add_column("número", justify="right")
    grid.add_column("complemento")
    grid.add_column("bairro")
    grid.add_column("cidade")
    grid.add_column("estado")
    grid.add_column("cep")
    grid.add_column("país")
    grid.add_row(
        str(address.id),
        address.street,
        str(address.number),
        address.complement or "—",
        address.neighborhood,
        address.city,
        address.state,
        address.zip,
        address.country,
    )
    return grid


def occurrence_table(occurrence, title="Ocorrência"):
    grid = table(title)
    grid.add_column("id", justify="right", style=TITLE)
    grid.add_column("tipo")
    grid.add_column("status")
    grid.add_column("entrega", justify="right")
    grid.add_column("motorista")
    grid.add_column("data")
    grid.add_column("descrição")
    grid.add_row(
        str(occurrence.id),
        occurrence.type.value,
        _colored(occurrence.status, _OCCURRENCE_STATUS),
        str(occurrence.delivery.id),
        occurrence.driver.full_name,
        occurrence.date.strftime("%Y-%m-%d"),
        occurrence.description,
    )
    return grid


def _colored(value, styles):
    return "[{color}]{text}[/{color}]".format(
        color=styles.get(value, "white"),
        text=value.value,
    )
