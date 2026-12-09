"""Interactive menu. Each label calls one use case and leaves the rules there."""

from questionary import Separator

from domain.exceptions import DomainError
from infrastructure.databases.sqlite import default_database_path
from interfaces.cli.clients import get_client
from interfaces.cli.clients import list_clients
from interfaces.cli.collections import get_collection
from interfaces.cli.collections import list_collections
from interfaces.cli.consolidated import build_output
from interfaces.cli.consolidated import list_operations
from interfaces.cli.consolidated import reprocess
from interfaces.cli.deliveries import get_delivery
from interfaces.cli.deliveries import list_deliveries
from interfaces.cli.drivers import get_driver
from interfaces.cli.drivers import list_drivers
from interfaces.cli.intake import attach_file
from interfaces.cli.intake import ingest_source
from interfaces.cli.intake import ingest_sources
from interfaces.cli.intake import get_intake
from interfaces.cli.intake import list_intake
from interfaces.cli.audit import get_audit
from interfaces.cli.audit import list_audit
from interfaces.cli.lineage import get_lineage
from interfaces.cli.lineage import list_lineage
from interfaces.cli.intake import run_pass
from interfaces.cli.occurrences import get_occurrence
from interfaces.cli.occurrences import list_occurrences
from interfaces.cli.pipeline import run_pipeline
from interfaces.cli.pipeline import sync
from interfaces.cli.runs import get_run
from interfaces.cli.runs import list_runs
from interfaces.cli.routes import get_route
from interfaces.cli.routes import list_routes
from interfaces.cli.tickets import get_ticket
from interfaces.cli.tickets import list_tickets
from interfaces.cli.units import get_unit
from interfaces.cli.units import list_units
from interfaces.cli.style import error
from interfaces.cli.style import section
from interfaces.cli.style import select
from interfaces.cli.style import separator
from interfaces.cli.style import success
from interfaces.cli.style import warning

_EXIT = "Exit"


def _enqueue_pass(database_path):
    """Load Redis only when the operator queues a worker pass."""
    from interfaces.cli.intake.enqueue_pass import run as enqueue
    enqueue(database_path)


_MENU = [
    Separator("Pipeline"),
    ("Run pipeline", run_pipeline.run),
    ("Sync", sync.run),
    Separator("Intake"),
    ("Attach file", attach_file.run),
    ("Ingest source", ingest_source.run),
    ("Ingest all sources", ingest_sources.run),
    ("Run one pass", run_pass.run),
    ("Enqueue one pass", _enqueue_pass),
    ("List intake rows", list_intake.run),
    ("Get intake row", get_intake.run),
    Separator("Clients"),
    ("List clients", list_clients.run),
    ("Get client", get_client.run),
    Separator("Units"),
    ("List units", list_units.run),
    ("Get unit", get_unit.run),
    Separator("Drivers"),
    ("List drivers", list_drivers.run),
    ("Get driver", get_driver.run),
    Separator("Collections"),
    ("List collections", list_collections.run),
    ("Get collection", get_collection.run),
    Separator("Tickets"),
    ("List tickets", list_tickets.run),
    ("Get ticket", get_ticket.run),
    Separator("Deliveries"),
    ("List deliveries", list_deliveries.run),
    ("Get delivery", get_delivery.run),
    Separator("Routes"),
    ("List routes", list_routes.run),
    ("Get route", get_route.run),
    Separator("Occurrences"),
    ("List occurrences", list_occurrences.run),
    ("Get occurrence", get_occurrence.run),
    Separator("Consolidated"),
    ("Build consolidated output", build_output.run),
    ("Reprocess", reprocess.run),
    ("List daily operations", list_operations.run),
    Separator("Lineage"),
    ("List lineage", list_lineage.run),
    ("Get lineage", get_lineage.run),
    Separator("Change audit"),
    ("List change audit", list_audit.run),
    ("Get change audit", get_audit.run),
    Separator("Runs"),
    ("Run log", list_runs.run),
    ("Get run", get_run.run),
    Separator(),
    (_EXIT, None),
]


def run(database_path=None):
    """Show the menu until the operator exits. The synchronous pass stays available."""
    if database_path is None:
        database_path = str(default_database_path())
    labels = [_choice(item) for item in _MENU]
    handlers = {
        label: action
        for item in _MENU
        if isinstance(item, tuple)
        for label, action in [item]
    }
    while True:
        separator()
        section("Simple Batch Lane")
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
            action(database_path)
        except KeyboardInterrupt:
            warning("Operation cancelled.")
        except DomainError as caught:
            error(str(caught))
        except Exception as caught:
            error(str(caught))


def _choice(item):
    """Label of a menu row. A separator is shown as its own title."""
    if isinstance(item, tuple):
        return item[0]
    return item
