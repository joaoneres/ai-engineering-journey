from typing import List, Optional, Protocol

from domain.entities.delivery import Delivery


class DeliveryRepository(Protocol):
    def get_by_id(self, delivery_id: int) -> Optional[Delivery]:
        ...

    def save(self, delivery: Delivery) -> Delivery:
        ...

    def get_by_customer(self, customer_id: int) -> List[Delivery]:
        ...
