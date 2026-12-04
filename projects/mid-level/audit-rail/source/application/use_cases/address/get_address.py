from typing import Optional

from domain.entities.address import Address
from domain.unit_of_work import UnitOfWork


class GetAddressUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self, address_id: int) -> Optional[Address]:
        with self._unit_of_work as unit_of_work:
            return unit_of_work.addresses.get_by_id(address_id)
