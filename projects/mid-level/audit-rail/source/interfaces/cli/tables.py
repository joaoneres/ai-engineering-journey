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


def delivery_table(delivery, title="Delivery"):
    grid = table(title)
    grid.add_column("id", justify="right", style=TITLE)
    grid.add_column("status")
    grid.add_column("customer")
    grid.add_column("driver")
    grid.add_column("date")
    grid.add_column("amount", justify="right")
    grid.add_row(
        str(delivery.id),
        _colored(delivery.payment_status, _DELIVERY_STATUS),
        delivery.customer.full_name,
        delivery.driver.full_name,
        delivery.date.strftime("%Y-%m-%d"),
        money(delivery.currency, delivery.price),
    )
    return grid


def payment_table(payment, title="Payment"):
    paid_at = "—" if payment.paid_at is None else payment.paid_at.strftime("%Y-%m-%d %H:%M")
    grid = table(title)
    grid.add_column("id", justify="right", style=TITLE)
    grid.add_column("method")
    grid.add_column("status")
    grid.add_column("delivery", justify="right")
    grid.add_column("amount", justify="right")
    grid.add_column("paid at")
    grid.add_column("refunded")
    grid.add_row(
        str(payment.id),
        payment.method,
        _colored(payment.status, _PAYMENT_STATUS),
        str(payment.delivery.id),
        money(payment.currency, payment.amount),
        paid_at,
        "yes" if payment.refunded else "no",
    )
    return grid


def customer_table(customer, title="Customer"):
    grid = table(title)
    grid.add_column("id", justify="right", style=TITLE)
    grid.add_column("name")
    grid.add_column("email")
    grid.add_column("phone")
    grid.add_column("age", justify="right")
    grid.add_column("document")
    grid.add_row(
        str(customer.id),
        customer.full_name,
        customer.email,
        customer.phone,
        str(customer.age),
        customer.document,
    )
    return grid


def driver_table(driver, title="Driver"):
    grid = table(title)
    grid.add_column("id", justify="right", style=TITLE)
    grid.add_column("name")
    grid.add_column("phone")
    grid.add_column("document")
    grid.add_row(
        str(driver.id),
        driver.full_name,
        driver.phone,
        driver.document,
    )
    return grid


def address_table(address, title="Address"):
    grid = table(title)
    grid.add_column("id", justify="right", style=TITLE)
    grid.add_column("street")
    grid.add_column("number", justify="right")
    grid.add_column("complement")
    grid.add_column("neighborhood")
    grid.add_column("city")
    grid.add_column("state")
    grid.add_column("zip")
    grid.add_column("country")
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


def occurrence_table(occurrence, title="Occurrence"):
    grid = table(title)
    grid.add_column("id", justify="right", style=TITLE)
    grid.add_column("type")
    grid.add_column("status")
    grid.add_column("delivery", justify="right")
    grid.add_column("driver")
    grid.add_column("date")
    grid.add_column("description")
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
