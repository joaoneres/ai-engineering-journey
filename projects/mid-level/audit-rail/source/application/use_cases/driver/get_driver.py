from typing import Optional

from domain.entities.driver import Driver
from domain.unit_of_work import UnitOfWork


class GetDriverUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self, driver_id: int) -> Optional[Driver]:
        with self._unit_of_work as unit_of_work:
            return unit_of_work.drivers.get_by_id(driver_id)
