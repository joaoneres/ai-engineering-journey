from application.use_cases.audit.list_audit_events import AuditEventsUseCase
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import warning


def run(unit_of_work):
    section("Audit events")
    events = AuditEventsUseCase(unit_of_work).execute()
    if not events:
        warning("No audit events.")
        return
    for event in events:
        console.print(event)
