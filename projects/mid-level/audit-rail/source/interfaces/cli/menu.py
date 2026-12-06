from questionary import Separator

from domain.exceptions.business_rule_error import BusinessRuleError
from domain.exceptions.not_found import NotFound
from domain.exceptions.validation_error import ValidationError
from infrastructure.unit_of_work.unit_of_work import SqlAlchemyUnitOfWork
from interfaces.cli import approve_refund
from interfaces.cli import create_address
from interfaces.cli import create_customer
from interfaces.cli import create_delivery
from interfaces.cli import create_driver
from interfaces.cli import create_occurrence
from interfaces.cli import create_payment
from interfaces.cli import find_address
from interfaces.cli import get_address
from interfaces.cli import get_customer
from interfaces.cli import get_delivery
from interfaces.cli import get_driver
from interfaces.cli import get_occurrence
from interfaces.cli import get_payment
from interfaces.cli import list_audit_events
from interfaces.cli import list_cached_summary
from interfaces.cli import list_deliveries
from interfaces.cli import reset_cached_summary
from interfaces.cli.style import error
from interfaces.cli.style import section
from interfaces.cli.style import select
from interfaces.cli.style import separator
from interfaces.cli.style import success
from interfaces.cli.style import warning

_EXIT = "Sair"
_MENU = [
    Separator("Entrega"),
    ("Criar entrega", create_delivery.run),
    ("Consultar entrega", get_delivery.run),
    ("Listar entregas", list_deliveries.run),
    Separator("Pagamento"),
    ("Criar pagamento", create_payment.run),
    ("Consultar pagamento", get_payment.run),
    Separator("Reembolso"),
    ("Aprovar reembolso", approve_refund.run),
    Separator("Ocorrência"),
    ("Criar ocorrência", create_occurrence.run),
    ("Consultar ocorrência", get_occurrence.run),
    Separator("Cliente"),
    ("Criar cliente", create_customer.run),
    ("Consultar cliente", get_customer.run),
    Separator("Motorista"),
    ("Criar motorista", create_driver.run),
    ("Consultar motorista", get_driver.run),
    Separator("Endereço"),
    ("Criar endereço", create_address.run),
    ("Consultar endereço", get_address.run),
    ("Buscar endereço", find_address.run),
    Separator("Resumo"),
    ("Resumo em cache", list_cached_summary.run),
    ("Limpar cache do resumo", reset_cached_summary.run),
    Separator("Auditoria"),
    ("Eventos de auditoria", list_audit_events.run),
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
            choice = select("O que você quer fazer?", labels)
        except KeyboardInterrupt:
            success("Até logo.")
            return
        if choice is None or choice == _EXIT:
            success("Até logo.")
            return
        action = handlers[choice]
        separator()
        try:
            action(unit_of_work)
        except KeyboardInterrupt:
            warning("Operação cancelada.")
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
