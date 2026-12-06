from application.use_cases.audit.record_audit_event import record_audit_event
from application.use_cases.guards import require_id
from domain.entities.driver import Driver
from domain.exceptions.not_found import NotFound
from domain.unit_of_work import UnitOfWork


class GetDriverUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self, driver_id: int) -> Driver:
        require_id(driver_id, "Driver id")
        with self._unit_of_work as unit_of_work:
            driver = unit_of_work.drivers.get_by_id(driver_id)
            record_audit_event(
                unit_of_work,
                "get_driver",
                "driver",
                None,
                None if driver is None else {"id": driver.id},
            )
            if driver is None:
                raise NotFound("Driver was not found.")
            return driver
