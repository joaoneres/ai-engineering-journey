from typing import List, Optional, Protocol, Tuple

from domain.entities.delivery import Delivery


class DeliveryRepository(Protocol):
    def get_by_id(self, delivery_id: int) -> Optional[Delivery]:
        ...

    def save(self, delivery: Delivery) -> Delivery:
        ...

    def get_by_customer(self, customer_id: int) -> List[Delivery]:
        ...

    def count(self) -> int:
        ...

    def list_all(self) -> List[Delivery]:
        ...

    def find_paginated(
        self,
        page: int,
        size: int = 10,
        status: Optional[str] = None,
        period: Optional[tuple] = None,
        customer_id: Optional[int] = None,
        driver_id: Optional[int] = None,
        refunded: Optional[bool] = None,
    ) -> Tuple[List[Delivery], int]:
        ...
