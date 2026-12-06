from application.use_cases.audit.list_audit_events import AuditEventsUseCase
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import table
from interfaces.cli.style import warning


def run(unit_of_work):
    section("Eventos de auditoria")
    events = AuditEventsUseCase(unit_of_work).execute()
    if not events:
        warning("Nenhum evento de auditoria.")
        return
    console.print(_events_table(events))


def _events_table(events):
    grid = table("Eventos de auditoria")
    grid.add_column("tipo")
    grid.add_column("usuário")
    grid.add_column("entidade")
    grid.add_column("anterior")
    grid.add_column("novo")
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
