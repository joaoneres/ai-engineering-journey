from datetime import datetime, timedelta

from application.use_cases.delivery.list_deliveries import ListDeliveriesUseCase
from domain.enums.delivery_payment_status import DeliveryPaymentStatus
from domain.exceptions.validation_error import ValidationError
from interfaces.cli.style import TITLE
from interfaces.cli.style import ask
from interfaces.cli.style import console
from interfaces.cli.style import money
from interfaces.cli.style import section
from interfaces.cli.style import select
from interfaces.cli.style import table
from interfaces.cli.style import warning

_STATUS_STYLE = {
    DeliveryPaymentStatus.PAID: "green",
    DeliveryPaymentStatus.PENDING: "yellow",
    DeliveryPaymentStatus.CANCELLED: "red",
}


def run(unit_of_work):
    section("Listar entregas")
    page = _integer("Página", "1")
    size = _integer("Tamanho da página", "10")
    status = _status_filter()
    period = _period()
    customer_id = _optional_integer("Id do cliente (vazio para todos)")
    driver_id = _optional_integer("Id do motorista (vazio para todos)")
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
        warning("Nenhuma entrega encontrada. Total: {0}.".format(total))
        return
    console.print(_delivery_table(deliveries))
    console.print("Total: {0}.".format(total), style=TITLE)


def _delivery_table(deliveries):
    grid = table("Entregas")
    grid.add_column("id", justify="right", style=TITLE)
    grid.add_column("status")
    grid.add_column("cliente")
    grid.add_column("motorista")
    grid.add_column("data")
    grid.add_column("valor", justify="right")
    for delivery in deliveries:
        status = delivery.payment_status
        grid.add_row(
            str(delivery.id),
            "[{style}]{status}[/{style}]".format(
                style=_STATUS_STYLE.get(status, "white"),
                status=status.value,
            ),
            delivery.customer.full_name,
            delivery.driver.full_name,
            delivery.date.strftime("%Y-%m-%d"),
            money(delivery.currency, delivery.price),
        )
    return grid


def _integer(message, default):
    value = _ask(message, default)
    if not value.isdigit() or int(value) < 1:
        raise ValidationError("Enter a valid positive integer.")
    return int(value)


def _optional_integer(message):
    value = _ask(message)
    if not value:
        return None
    if not value.isdigit() or int(value) < 1:
        raise ValidationError("Enter a valid positive integer.")
    return int(value)


def _period():
    choice = select(
        "Período",
        ["Hoje", "Esta semana", "Este mês", "Personalizado", "Pular"],
    )
    if choice == "Pular":
        return None
    if choice == "Personalizado":
        start = _date("Data inicial (YYYY-MM-DD)")
        end = _date("Data final (YYYY-MM-DD)")
        if start is None and end is None:
            return None
        return (start, _end_of_day(end) if end else None)
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if choice == "Hoje":
        start = today
    elif choice == "Esta semana":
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
    try:
        return datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        raise ValidationError("Enter a date as YYYY-MM-DD.")


def _status_filter():
    choice = select(
        "Status",
        ["Todos"] + [status.value for status in DeliveryPaymentStatus],
    )
    if choice == "Todos":
        return None
    return choice


def _refund_filter():
    choice = select("Reembolso", ["Todos", "Só reembolsados", "Só não reembolsados"])
    if choice == "Só reembolsados":
        return True
    if choice == "Só não reembolsados":
        return False
    return None


def _ask(message, default=""):
    return ask(message, default)
