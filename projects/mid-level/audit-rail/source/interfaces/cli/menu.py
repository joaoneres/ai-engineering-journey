from infrastructure.unit_of_work.unit_of_work import SqlAlchemyUnitOfWork
from interfaces.cli import approve_refund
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

_EXIT = "Exit"
_ACTIONS = [
    ("List deliveries", list_deliveries.run),
    ("Approve refund", approve_refund.run),
    ("Cached summary", list_cached_summary.run),
    ("Reset summary cache", reset_cached_summary.run),
    ("Audit events", list_audit_events.run),
    (_EXIT, None),
]


def run(unit_of_work=None):
    if unit_of_work is None:
        unit_of_work = SqlAlchemyUnitOfWork()
    labels = [label for label, _action in _ACTIONS]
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
        action = dict(_ACTIONS)[choice]
        separator()
        try:
            action(unit_of_work)
        except KeyboardInterrupt:
            warning("Operation cancelled.")
        except Exception as caught:
            error(str(caught))
