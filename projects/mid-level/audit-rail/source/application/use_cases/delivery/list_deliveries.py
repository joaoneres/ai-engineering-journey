from typing import List, Optional, Tuple

from application.use_cases.audit.record_audit_event import record_audit_event
from application.use_cases.guards import require_id
from domain.entities.delivery import Delivery
from domain.enums.delivery_payment_status import DeliveryPaymentStatus
from domain.enums.parse_enum import parse_enum
from domain.unit_of_work import UnitOfWork


class ListDeliveriesUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(
        self,
        page: int,
        size: int = 10,
        status: Optional[str] = None,
        period: Optional[tuple] = None,
        customer_id: Optional[int] = None,
        driver_id: Optional[int] = None,
        refund: Optional[bool] = None,
    ) -> Tuple[List[Delivery], int]:
        require_id(page, "Page")
        require_id(size, "Page size")
        with self._unit_of_work as unit_of_work:
            if status:
                status = parse_enum(DeliveryPaymentStatus, status)
            deliveries, total = unit_of_work.deliveries.find_paginated(
                page,
                size,
                status=status or None,
                period=period or None,
                customer_id=customer_id,
                driver_id=driver_id,
                refunded=refund,
            )
            record_audit_event(
                unit_of_work,
                "list_deliveries",
                "delivery",
                None,
                {
                    "page": page,
                    "size": size,
                    "status": status,
                    "period": period,
                    "customer_id": customer_id,
                    "driver_id": driver_id,
                    "refund": refund,
                    "total": total,
                },
            )
            return deliveries, total
