from domain.unit_of_work import UnitOfWork


class AuditEventsUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self):
        with self._unit_of_work as unit_of_work:
            return unit_of_work.audit_events.list()
