from typing import List, Optional, Protocol

from domain.entities.payment import Payment


class PaymentRepository(Protocol):
    def get_by_id(self, payment_id: int) -> Optional[Payment]:
        ...

    def save(self, payment: Payment) -> Payment:
        ...

    def get_by_delivery(self, delivery_id: int) -> List[Payment]:
        ...

    def list_all(self) -> List[Payment]:
        ...

    def count(self, status: Optional[str] = None) -> int:
        ...

    def sum_amount(self, status: Optional[str] = None) -> int:
        ...
