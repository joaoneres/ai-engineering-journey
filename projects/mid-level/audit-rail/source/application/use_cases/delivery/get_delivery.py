from typing import Optional

from application.use_cases.audit.record_audit_event import record_audit_event
from domain.entities.delivery import Delivery
from domain.unit_of_work import UnitOfWork


class GetDeliveryUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self, delivery_id: int) -> Optional[Delivery]:
        with self._unit_of_work as unit_of_work:
            delivery = unit_of_work.deliveries.get_by_id(delivery_id)
            record_audit_event(
                unit_of_work,
                "get_delivery",
                "delivery",
                None,
                None if delivery is None else {"id": delivery.id},
            )
            return delivery
