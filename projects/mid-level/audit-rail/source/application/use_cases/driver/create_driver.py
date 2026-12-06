from application.use_cases.audit.record_audit_event import record_audit_event
from application.use_cases.guards import require_text
from domain.entities.driver import Driver
from domain.unit_of_work import UnitOfWork


class CreateDriverUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(
        self,
        full_name: str,
        phone: str,
        document: str,
    ) -> Driver:
        full_name = require_text(full_name, "Full name", 255)
        phone = require_text(phone, "Phone", 30)
        document = require_text(document, "Document", 50)
        with self._unit_of_work as unit_of_work:
            driver = Driver(
                id=None,
                full_name=full_name,
                phone=phone,
                document=document,
            )
            saved = unit_of_work.drivers.save(driver)
            unit_of_work.commit()
            record_audit_event(
                unit_of_work,
                "create_driver",
                "driver",
                None,
                {"id": saved.id, "full_name": saved.full_name},
            )
            return saved
