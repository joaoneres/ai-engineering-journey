from questionary import Separator

from domain.exceptions.business_rule_error import BusinessRuleError
from domain.exceptions.not_found import NotFound
from domain.exceptions.validation_error import ValidationError
from infrastructure.unit_of_work.unit_of_work import SqlAlchemyUnitOfWork
from interfaces.cli.address import create_address
from interfaces.cli.address import find_address
from interfaces.cli.address import get_address
from interfaces.cli.audit import list_audit_events
from interfaces.cli.customer import create_customer
from interfaces.cli.customer import get_customer
from interfaces.cli.delivery import create_delivery
from interfaces.cli.delivery import get_delivery
from interfaces.cli.delivery import list_deliveries
from interfaces.cli.driver import create_driver
from interfaces.cli.driver import get_driver
from interfaces.cli.occurrence import create_occurrence
from interfaces.cli.occurrence import get_occurrence
from interfaces.cli.occurrence import update_occurrence_status
from interfaces.cli.payment import create_payment
from interfaces.cli.payment import get_payment
from interfaces.cli.payment import mark_payment_paid
from interfaces.cli.refund import approve_refund
from interfaces.cli.summary import list_cached_summary
from interfaces.cli.summary import reset_cached_summary
from interfaces.cli.style import error
from interfaces.cli.style import section
from interfaces.cli.style import select
from interfaces.cli.style import separator
from interfaces.cli.style import success
from interfaces.cli.style import warning

_EXIT = "Exit"
_MENU = [
    Separator("Delivery"),
    ("Create delivery", create_delivery.run),
    ("Get delivery", get_delivery.run),
    ("List deliveries", list_deliveries.run),
    Separator("Payment"),
    ("Create payment", create_payment.run),
    ("Get payment", get_payment.run),
    ("Mark payment as paid", mark_payment_paid.run),
    Separator("Refund"),
    ("Approve refund", approve_refund.run),
    Separator("Occurrence"),
    ("Create occurrence", create_occurrence.run),
    ("Get occurrence", get_occurrence.run),
    ("Update occurrence status", update_occurrence_status.run),
    Separator("Customer"),
    ("Create customer", create_customer.run),
    ("Get customer", get_customer.run),
    Separator("Driver"),
    ("Create driver", create_driver.run),
    ("Get driver", get_driver.run),
    Separator("Address"),
    ("Create address", create_address.run),
    ("Get address", get_address.run),
    ("Find address", find_address.run),
    Separator("Summary"),
    ("Cached summary", list_cached_summary.run),
    ("Clear summary cache", reset_cached_summary.run),
    Separator("Audit"),
    ("Audit events", list_audit_events.run),
    Separator(),
    (_EXIT, None),
]


def run(unit_of_work=None):
    if unit_of_work is None:
        unit_of_work = SqlAlchemyUnitOfWork()
    labels = [_choice(item) for item in _MENU]
    handlers = {
        label: action
        for item in _MENU
        if isinstance(item, tuple)
        for label, action in [item]
    }
    while True:
        separator()
        section("Audit Rail")
        try:
            choice = select("What do you want to do?", labels)
        except KeyboardInterrupt:
            success("Goodbye.")
            return
        if choice is None or choice == _EXIT:
            success("Goodbye.")
            return
        action = handlers[choice]
        separator()
        try:
            action(unit_of_work)
        except KeyboardInterrupt:
            warning("Operation cancelled.")
        except NotFound as caught:
            warning(str(caught))
        except (ValidationError, BusinessRuleError) as caught:
            error(str(caught))
        except Exception as caught:
            error(str(caught))


def _choice(item):
    if isinstance(item, tuple):
        return item[0]
    return item
