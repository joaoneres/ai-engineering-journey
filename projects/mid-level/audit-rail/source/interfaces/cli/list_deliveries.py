from datetime import datetime, timedelta

from rich.table import Table

from application.use_cases.delivery.list_deliveries import ListDeliveriesUseCase
from domain.enums.delivery_payment_status import DeliveryPaymentStatus
from interfaces.cli.style import TITLE
from interfaces.cli.style import ask
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import select
from interfaces.cli.style import warning

_STATUS_STYLE = {
    DeliveryPaymentStatus.PAID: "green",
    DeliveryPaymentStatus.PENDING: "yellow",
    DeliveryPaymentStatus.CANCELLED: "red",
}


def run(unit_of_work):
    section("List deliveries")
    page = _integer("Page", "1")
    size = _integer("Page size", "10")
    status = _status_filter()
    period = _period()
    customer_id = _optional_integer("Customer id (empty for all)")
    driver_id = _optional_integer("Driver id (empty for all)")
    refund = _refund_filter()
    deliveries, total = ListDeliveriesUseCase(unit_of_work).execute(
        page,
        size,
        status=status,
        period=period,
        customer_id=customer_id,
        driver_id=driver_id,
        refund=refund,
    )
    if not deliveries:
        warning("No deliveries found. Total: {0}.".format(total))
        return
    console.print(_delivery_table(deliveries))
    console.print("Total: {0}.".format(total), style=TITLE)


def _delivery_table(deliveries):
    table = Table(
        title="Deliveries",
        header_style="bold {0}".format(TITLE),
        border_style=TITLE,
        title_style="bold {0}".format(TITLE),
        padding=(0, 1),
    )
    table.add_column("id", justify="right", style=TITLE)
    table.add_column("status")
    table.add_column("customer")
    table.add_column("driver")
    table.add_column("date")
    table.add_column("amount", justify="right")
    for delivery in deliveries:
        status = delivery.payment_status
        table.add_row(
            str(delivery.id),
            "[{style}]{status}[/{style}]".format(
                style=_STATUS_STYLE.get(status, "white"),
                status=status.value,
            ),
            delivery.customer.full_name,
            delivery.driver.full_name,
            delivery.date.strftime("%Y-%m-%d"),
            "{currency} {amount:.2f}".format(
                currency=delivery.currency,
                amount=delivery.price / 100.0,
            ),
        )
    return table


def _integer(message, default):
    value = _ask(message, default)
    return int(value)


def _optional_integer(message):
    value = _ask(message)
    if not value:
        return None
    return int(value)


def _period():
    choice = select(
        "Period",
        ["Today", "This week", "This month", "Custom", "Skip"],
    )
    if choice == "Skip":
        return None
    if choice == "Custom":
        start = _date("Start date (YYYY-MM-DD)")
        end = _date("End date (YYYY-MM-DD)")
        if start is None and end is None:
            return None
        return (start, _end_of_day(end) if end else None)
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if choice == "Today":
        start = today
    elif choice == "This week":
        start = today - timedelta(days=7)
    else:
        start = today - timedelta(days=30)
    return (start, _end_of_day(today))


def _end_of_day(day):
    return day.replace(hour=23, minute=59, second=59, microsecond=999999)


def _date(message):
    value = _ask(message)
    if not value:
        return None
    return datetime.strptime(value, "%Y-%m-%d")


def _status_filter():
    choice = select(
        "Status",
        ["All"] + [status.value for status in DeliveryPaymentStatus],
    )
    if choice == "All":
        return None
    return choice


def _refund_filter():
    choice = select("Refund", ["All", "Refunded only", "Not refunded only"])
    if choice == "Refunded only":
        return True
    if choice == "Not refunded only":
        return False
    return None


def _ask(message, default=""):
    return ask(message, default)
