from typing import Optional

from application.use_cases.audit.record_audit_event import record_audit_event
from domain.entities.customer import Customer
from domain.unit_of_work import UnitOfWork


class GetCustomerUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self, customer_id: int) -> Optional[Customer]:
        with self._unit_of_work as unit_of_work:
            customer = unit_of_work.customers.get_by_id(customer_id)
            record_audit_event(
                unit_of_work,
                "get_customer",
                "customer",
                None,
                None if customer is None else {"id": customer.id},
            )
            return customer
