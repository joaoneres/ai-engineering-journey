from typing import List, Optional, Tuple

from domain.entities.delivery import Delivery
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
        with self._unit_of_work as unit_of_work:
            return unit_of_work.deliveries.find_paginated(
                page,
                size,
                status=status or None,
                period=period or None,
                customer_id=customer_id,
                driver_id=driver_id,
                refunded=refund,
            )
