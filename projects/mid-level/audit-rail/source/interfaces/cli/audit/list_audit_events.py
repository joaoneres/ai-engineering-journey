from application.use_cases.audit.list_audit_events import AuditEventsUseCase
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import table
from interfaces.cli.style import warning


def run(unit_of_work):
    section("Audit events")
    events = AuditEventsUseCase(unit_of_work).execute()
    if not events:
        warning("No audit events.")
        return
    console.print(_events_table(events))


def _events_table(events):
    grid = table("Audit events")
    grid.add_column("type")
    grid.add_column("user")
    grid.add_column("entity")
    grid.add_column("previous")
    grid.add_column("new")
    for event in events:
        grid.add_row(
            str(event.get("type", "")),
            str(event.get("user", "")),
            str(event.get("entity", "")),
            _cell(event.get("old")),
            _cell(event.get("new")),
        )
    return grid


def _cell(value):
    if value is None:
        return "—"
    return str(value)
