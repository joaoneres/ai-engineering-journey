from typing import Optional

from domain.entities.customer import Customer
from domain.unit_of_work import UnitOfWork


class GetCustomerUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self, customer_id: int) -> Optional[Customer]:
        with self._unit_of_work as unit_of_work:
            return unit_of_work.customers.get_by_id(customer_id)
