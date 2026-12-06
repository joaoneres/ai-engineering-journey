from rich.table import Table

from application.use_cases.audit.list_audit_events import AuditEventsUseCase
from interfaces.cli.style import TITLE
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import warning


def run(unit_of_work):
    section("Audit events")
    events = AuditEventsUseCase(unit_of_work).execute()
    if not events:
        warning("No audit events.")
        return
    console.print(_events_table(events))


def _events_table(events):
    table = Table(
        title="Audit events",
        header_style="bold {0}".format(TITLE),
        border_style=TITLE,
        title_style="bold {0}".format(TITLE),
        padding=(0, 1),
    )
    table.add_column("type")
    table.add_column("user")
    table.add_column("entity")
    table.add_column("old")
    table.add_column("new")
    for event in events:
        table.add_row(
            str(event.get("type", "")),
            str(event.get("user", "")),
            str(event.get("entity", "")),
            _cell(event.get("old")),
            _cell(event.get("new")),
        )
    return table


def _cell(value):
    if value is None:
        return "—"
    return str(value)
