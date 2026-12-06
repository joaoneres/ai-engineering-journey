from typing import Optional

from application.use_cases.audit.record_audit_event import record_audit_event
from domain.entities.driver import Driver
from domain.unit_of_work import UnitOfWork


class GetDriverUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self, driver_id: int) -> Optional[Driver]:
        with self._unit_of_work as unit_of_work:
            driver = unit_of_work.drivers.get_by_id(driver_id)
            record_audit_event(
                unit_of_work,
                "get_driver",
                "driver",
                None,
                None if driver is None else {"id": driver.id},
            )
            return driver
