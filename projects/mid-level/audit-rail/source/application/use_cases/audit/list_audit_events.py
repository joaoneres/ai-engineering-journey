from application.use_cases.audit.record_audit_event import record_audit_event
from domain.unit_of_work import UnitOfWork


class AuditEventsUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self):
        with self._unit_of_work as unit_of_work:
            events = unit_of_work.audit_events.list()
            record_audit_event(
                unit_of_work,
                "list_audit_events",
                "audit_event",
                None,
                {"count": len(events)},
            )
            return events
